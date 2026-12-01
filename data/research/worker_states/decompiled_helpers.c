// ================= _HoldStrong::Map::Buildings::BuildingsState::isFarmTileReadyForWheatStageChange @ 0040cb90 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

undefined4 __thiscall
_HoldStrong::Map::Buildings::BuildingsState::isFarmTileReadyForWheatStageChange
          (BuildingsState *this,int param_1)

{
  short sVar1;
  int iVar2;
  int *piVar3;
  int iVar4;
  bool bVar5;
  bool bVar6;
  
  iVar4 = 0;
  piVar3 = &DAT_BuildingsState.buildings[param_1].tileRef1;
  do {
    DAT_BuildingsState.farmerDestinationTile = *piVar3;
    iVar2 = (int)(char)DAT_TileMapState.DamageLayer[DAT_BuildingsState.farmerDestinationTile];
    sVar1 = *(short *)&DAT_BuildingsState.buildings[param_1].wheatGrowStateRelated;
    if (sVar1 == 6) {
      if (10 < iVar2) {
        bVar6 = SBORROW4(iVar2,0x65);
        bVar5 = iVar2 + -0x65 < 0;
        goto LAB_0040cc12;
      }
    }
    else if (sVar1 == 8) {
      if (iVar2 == 0x79) {
        return 1;
      }
    }
    else if (sVar1 == 3) {
      if (iVar2 == 0) {
        return 1;
      }
      if (iVar2 == 0x78) {
        return 1;
      }
      if (100 < iVar2) {
        bVar6 = SBORROW4(iVar2,0x78);
        bVar5 = iVar2 + -0x78 < 0;
LAB_0040cc12:
        if (bVar6 != bVar5) {
          return 1;
        }
      }
    }
    else {
      if (sVar1 != 5) {
        return 0;
      }
      if (0 < iVar2) {
        bVar6 = SBORROW4(iVar2,2);
        bVar5 = iVar2 + -2 < 0;
        goto LAB_0040cc12;
      }
    }
    iVar4 = iVar4 + 1;
    piVar3 = piVar3 + 1;
    if (0x23 < iVar4) {
      return 0;
    }
  } while( true );
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::setNewOnFarmDestination @ 0040ea00 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

undefined4 __thiscall
_HoldStrong::Map::Buildings::BuildingsState::setNewOnFarmDestination
          (BuildingsState *this,int buildingID)

{
  byte bVar1;
  ushort uVar2;
  short sVar3;
  short sVar4;
  int tile;
  Building *pBVar5;
  int iVar6;
  uint uVar7;
  int iVar8;
  uint uVar9;
  uint uVar10;
  int iVar11;
  int iVar12;
  int local_8;
  
  iVar6 = buildingID;
  uVar9 = (uint)DAT_BuildingsState.buildings[buildingID].buildingEntryX;
  uVar7 = (uint)DAT_BuildingsState.buildings[buildingID].buildingEntryY;
  if (((uVar9 < 400) && (uVar7 < 400)) && (*(char *)(uVar7 * 400 + 0x21aec98 + uVar9) != '\0')) {
    uVar2 = DAT_TileMapState.PathConnectionLayer
            [DAT_ViewportRenderState.translationMatrix[uVar7].addXgetTile + uVar9];
    pBVar5 = DAT_BuildingsState.buildings + buildingID;
    buildingID = buildingID * 0x32c + 0xf986fc;
    local_8 = 0;
    iVar12 = (uint)(*(short *)&pBVar5->field_0x26e == 0x51) * 2 + 2;
    do {
      tile = *(int *)buildingID;
      sVar3 = DAT_ViewportRenderState.tileTranslationMatrix_YComponent[tile];
      bVar1 = DAT_TileMapState.DamageLayer[tile];
      DAT_BuildingsState.farmerDestinationTile = tile;
      uVar7 = TileMapState::getTotalHeightAtTile(&DAT_TileMapState,tile);
      sVar4 = *(short *)&DAT_BuildingsState.buildings[iVar6].wheatGrowStateRelated;
      if (sVar4 == 5) {
        if ((int)(char)bVar1 - 0xeU < 0xe) {
          iVar11 = 0;
          do {
            DAT_BuildingsState.hopFarmerDestinationOffsetX =
                 DAT_TerrainDefinedData.clockwiseCardinalTranslationMatrix[iVar12].int.xOffset;
            DAT_BuildingsState.hopFarmerDestinationOffsetY =
                 *(int *)((int)DAT_TerrainDefinedData.clockwiseCardinalTranslationMatrix +
                         iVar12 * 8 + 4);
            iVar8 = DAT_TileMapState.directionTranslationMatrix[sVar3][iVar12] + tile;
            if ((DAT_TileMapState.PathConnectionLayer[iVar8] == uVar2) &&
               (uVar9 = TileMapState::getTotalHeightAtTile(&DAT_TileMapState,iVar8),
               uVar10 = (int)(uVar9 - uVar7) >> 0x1f,
               (int)((uVar9 - uVar7 ^ uVar10) - uVar10) < 0x10)) {
              return 1;
            }
            iVar12 = iVar12 + 2;
            if (7 < iVar12) {
              iVar12 = 0;
            }
            iVar11 = iVar11 + 1;
          } while (iVar11 < 4);
        }
      }
      else {
        if (sVar4 != 3) {
          return 0;
        }
        if ((uint)(int)(char)bVar1 < 2) {
          iVar11 = 0;
          do {
            DAT_BuildingsState.hopFarmerDestinationOffsetX =
                 DAT_TerrainDefinedData.clockwiseCardinalTranslationMatrix[iVar12].int.xOffset;
            DAT_BuildingsState.hopFarmerDestinationOffsetY =
                 *(int *)((int)DAT_TerrainDefinedData.clockwiseCardinalTranslationMatrix +
                         iVar12 * 8 + 4);
            iVar8 = DAT_TileMapState.directionTranslationMatrix[sVar3][iVar12] + tile;
            if ((DAT_TileMapState.PathConnectionLayer[iVar8] == uVar2) &&
               (uVar9 = TileMapState::getTotalHeightAtTile(&DAT_TileMapState,iVar8),
               uVar10 = (int)(uVar9 - uVar7) >> 0x1f,
               (int)((uVar9 - uVar7 ^ uVar10) - uVar10) < 0x10)) {
              return 1;
            }
            iVar12 = iVar12 + 2;
            if (7 < iVar12) {
              iVar12 = 0;
            }
            iVar11 = iVar11 + 1;
          } while (iVar11 < 4);
        }
      }
      buildingID = buildingID + 4;
      local_8 = local_8 + 1;
      if (0x17 < local_8) {
        return 0;
      }
    } while( true );
  }
  return 0;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::updateBuildingSignpostCounter @ 0040f360 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Map::Buildings::BuildingsState::updateBuildingSignpostCounter
          (BuildingsState *this,int param_1,int param_2)

{
  short sVar1;
  
  if (param_2 == 2) {
    DAT_BuildingsState.buildings[param_1].field14_0x2c = 0;
    DAT_BuildingsState.buildings[param_1].state = 0;
    DAT_BuildingsState.buildings[param_1].animationIndex = 0;
    return 0;
  }
  if (param_2 == 3) {
    DAT_BuildingsState.buildings[param_1].animationIncrement = 0;
  }
  else {
    DAT_BuildingsState.buildings[param_1].animationIncrement = 1;
  }
  sVar1 = DAT_BuildingsState.buildings[param_1].unknownStockpileOrSignpostRelated;
  DAT_BuildingsState.buildings[param_1].renderAnimation = (short)param_2;
  if (sVar1 == 0) {
    DAT_BuildingsState.buildings[param_1].renderAnimation = 0;
  }
  if (DAT_BuildingsState.buildings[param_1].renderAnimation == 0) {
    DAT_BuildingsState.buildings[param_1].animationIndex = 0;
    DAT_BuildingsState.buildings[param_1].field13_0x28 = 0;
    DAT_BuildingsState.buildings[param_1].field14_0x2c = 0;
  }
  return (int)DAT_BuildingsState.buildings[param_1].field14_0x2c;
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


// ================= _HoldStrong::Global::UpdateStockpile @ 00412360 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateStockpile(void)

{
  int *piVar1;
  int iVar2;
  bool bVar3;
  BOOLEnum BVar4;
  int playerID;
  int buildingID;
  bool bVar5;
  
  buildingID = DAT_CurrentBuildingID;
  playerID = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  bVar3 = false;
  bVar5 = DAT_GameSynchronyState.currentGameMode == GM_SOLITARY;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  if (((((bVar5) || (playerID != DAT_GameState.mapAndTime.somePlayerID)) &&
       (((byte)DAT_GameCore.mapTimeInTicks & 3) == 0)) &&
      ((DAT_GameState.playerDataArray[playerID].hasInitialResourceRecievingStarted == 0 &&
       (DAT_GameCore.gameMode_2 != GM_EDITOR)))) &&
     ((DAT_GameCore.gameMode_2 != GM_SIEGE_THAT &&
      (DAT_GameState.playerDataArray[playerID].someCountdown01 == 0)))) {
    if ((0 < DAT_GameState.playerDataArray[playerID].startResources[2]) &&
       (BVar4 = Map::Buildings::BuildingsState::buildingHasSpaceForResource
                          (&DAT_BuildingsState,buildingID,RT_WOOD), BVar4 != FALSE)) {
      iVar2 = DAT_GameState.playerDataArray[playerID].startResources[2];
      piVar1 = DAT_GameState.playerDataArray[playerID].currentResources + 2;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[playerID].startResources[2] = iVar2 + -1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceWood;
      *piVar1 = *piVar1 + 1;
      Map::Buildings::BuildingsState::computeResourceSumForBuilding(&DAT_BuildingsState,buildingID);
      DAT_GameState.playerDataArray[playerID].hasInitialResourceRecievingStarted = 1;
      Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
      bVar3 = true;
      buildingID = DAT_CurrentBuildingID;
    }
    if ((0 < DAT_GameState.playerDataArray[playerID].startResources[3]) &&
       (BVar4 = Map::Buildings::BuildingsState::buildingHasSpaceForResource
                          (&DAT_BuildingsState,buildingID,RT_HOPS), BVar4 != FALSE)) {
      iVar2 = DAT_GameState.playerDataArray[playerID].startResources[3];
      piVar1 = DAT_GameState.playerDataArray[playerID].currentResources + 3;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[playerID].startResources[3] = iVar2 + -1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceHops;
      *piVar1 = *piVar1 + 1;
      Map::Buildings::BuildingsState::computeResourceSumForBuilding(&DAT_BuildingsState,buildingID);
      DAT_GameState.playerDataArray[playerID].hasInitialResourceRecievingStarted = 1;
      Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
      bVar3 = true;
      buildingID = DAT_CurrentBuildingID;
    }
    if ((0 < DAT_GameState.playerDataArray[playerID].startResources[4]) &&
       (BVar4 = Map::Buildings::BuildingsState::buildingHasSpaceForResource
                          (&DAT_BuildingsState,buildingID,RT_STONE), BVar4 != FALSE)) {
      iVar2 = DAT_GameState.playerDataArray[playerID].startResources[4];
      piVar1 = DAT_GameState.playerDataArray[playerID].currentResources + 4;
      *piVar1 = *piVar1 + 1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceStone;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[playerID].startResources[4] = iVar2 + -1;
      Map::Buildings::BuildingsState::computeResourceSumForBuilding(&DAT_BuildingsState,buildingID);
      DAT_GameState.playerDataArray[playerID].hasInitialResourceRecievingStarted = 1;
      Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
      bVar3 = true;
      buildingID = DAT_CurrentBuildingID;
    }
    if ((0 < DAT_GameState.playerDataArray[playerID].startResources[6]) &&
       (BVar4 = Map::Buildings::BuildingsState::buildingHasSpaceForResource
                          (&DAT_BuildingsState,buildingID,RT_IRON), BVar4 != FALSE)) {
      iVar2 = DAT_GameState.playerDataArray[playerID].startResources[6];
      piVar1 = DAT_GameState.playerDataArray[playerID].currentResources + 6;
      *piVar1 = *piVar1 + 1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceIron;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[playerID].startResources[6] = iVar2 + -1;
      Map::Buildings::BuildingsState::computeResourceSumForBuilding(&DAT_BuildingsState,buildingID);
      DAT_GameState.playerDataArray[playerID].hasInitialResourceRecievingStarted = 1;
      Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
      bVar3 = true;
      buildingID = DAT_CurrentBuildingID;
    }
    if ((0 < DAT_GameState.playerDataArray[playerID].startResources[7]) &&
       (BVar4 = Map::Buildings::BuildingsState::buildingHasSpaceForResource
                          (&DAT_BuildingsState,buildingID,RT_PITCH), BVar4 != FALSE)) {
      iVar2 = DAT_GameState.playerDataArray[playerID].startResources[7];
      piVar1 = DAT_GameState.playerDataArray[playerID].currentResources + 7;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[playerID].startResources[7] = iVar2 + -1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourcePitch;
      *piVar1 = *piVar1 + 1;
      Map::Buildings::BuildingsState::computeResourceSumForBuilding(&DAT_BuildingsState,buildingID);
      DAT_GameState.playerDataArray[playerID].hasInitialResourceRecievingStarted = 1;
      Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
      bVar3 = true;
      buildingID = DAT_CurrentBuildingID;
    }
    if ((0 < DAT_GameState.playerDataArray[playerID].startResources[9]) &&
       (BVar4 = Map::Buildings::BuildingsState::buildingHasSpaceForResource
                          (&DAT_BuildingsState,buildingID,RT_WHEAT), BVar4 != FALSE)) {
      iVar2 = DAT_GameState.playerDataArray[playerID].startResources[9];
      piVar1 = DAT_GameState.playerDataArray[playerID].currentResources + 9;
      *piVar1 = *piVar1 + 1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceWheat;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[playerID].startResources[9] = iVar2 + -1;
      Map::Buildings::BuildingsState::computeResourceSumForBuilding(&DAT_BuildingsState,buildingID);
      DAT_GameState.playerDataArray[playerID].hasInitialResourceRecievingStarted = 1;
      Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
      bVar3 = true;
      buildingID = DAT_CurrentBuildingID;
    }
    if ((0 < DAT_GameState.playerDataArray[playerID].startResources[0xe]) &&
       (BVar4 = Map::Buildings::BuildingsState::buildingHasSpaceForResource
                          (&DAT_BuildingsState,buildingID,RT_ALE), BVar4 != FALSE)) {
      iVar2 = DAT_GameState.playerDataArray[playerID].startResources[0xe];
      piVar1 = DAT_GameState.playerDataArray[playerID].currentResources + 0xe;
      *piVar1 = *piVar1 + 1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceAle;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[playerID].startResources[0xe] = iVar2 + -1;
      Map::Buildings::BuildingsState::computeResourceSumForBuilding(&DAT_BuildingsState,buildingID);
      DAT_GameState.playerDataArray[playerID].hasInitialResourceRecievingStarted = 1;
      Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
      bVar3 = true;
      buildingID = DAT_CurrentBuildingID;
    }
    if ((DAT_GameState.playerDataArray[playerID].startResources[0x10] < 1) ||
       (BVar4 = Map::Buildings::BuildingsState::buildingHasSpaceForResource
                          (&DAT_BuildingsState,buildingID,RT_FLOUR), BVar4 == FALSE)) {
      if (!bVar3) {
        return;
      }
    }
    else {
      iVar2 = DAT_GameState.playerDataArray[playerID].startResources[0x10];
      piVar1 = DAT_GameState.playerDataArray[playerID].currentResources + 0x10;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[playerID].startResources[0x10] = iVar2 + -1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceFlour;
      *piVar1 = *piVar1 + 1;
      Map::Buildings::BuildingsState::computeResourceSumForBuilding(&DAT_BuildingsState,buildingID);
      DAT_GameState.playerDataArray[playerID].hasInitialResourceRecievingStarted = 1;
      Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
    }
    Map::Buildings::BuildingsState::countPlayerResources(&DAT_BuildingsState,playerID);
  }
  return;
}


// ================= _HoldStrong::Global::UpdateArmory @ 00412730 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateArmory(void)

{
  int *piVar1;
  short *psVar2;
  short sVar3;
  int buildingID;
  uint uVar4;
  int iVar5;
  char cVar6;
  int iVar7;
  int iVar8;
  int iVar9;
  bool bVar10;
  int local_20;
  int local_1c;
  int local_18;
  int local_14;
  int local_10;
  int local_c;
  int local_8;
  
  iVar7 = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  bVar10 = false;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  if (DAT_TileMapState.currentMapperCommand == M_MAPPER_NULL) {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].someResourceNumber = 0;
  }
  if ((((((byte)DAT_GameCore.mapTimeInTicks & 3) == 0) && (DAT_GameCore.gameMode_2 != GM_EDITOR)) &&
      (DAT_GameCore.gameMode_2 != GM_SIEGE_THAT)) &&
     (DAT_GameState.playerDataArray[iVar7].someCountdown01 == 0)) {
    iVar8 = DAT_GameState.playerDataArray[iVar7].startResources[0x11];
    if ((0 < iVar8) &&
       (uVar4 = Map::Buildings::BuildingsState::getArmoryIDIfSpaceLeft
                          (&DAT_BuildingsState,buildingID,0x11,iVar7,1), uVar4 != 0)) {
      bVar10 = true;
      piVar1 = DAT_GameState.playerDataArray[iVar7].currentResources + 0x11;
      *piVar1 = *piVar1 + 1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceBow;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[iVar7].startResources[0x11] = iVar8 + -1;
      DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown = 100;
    }
    if ((0 < DAT_GameState.playerDataArray[iVar7].startResources[0x12]) &&
       (uVar4 = Map::Buildings::BuildingsState::getArmoryIDIfSpaceLeft
                          (&DAT_BuildingsState,buildingID,0x12,iVar7,1), uVar4 != 0)) {
      iVar8 = DAT_GameState.playerDataArray[iVar7].startResources[0x12];
      piVar1 = DAT_GameState.playerDataArray[iVar7].currentResources + 0x12;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[iVar7].startResources[0x12] = iVar8 + -1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceCrossbow;
      *piVar1 = *piVar1 + 1;
      DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown = 100;
      bVar10 = true;
    }
    if ((0 < DAT_GameState.playerDataArray[iVar7].startResources[0x13]) &&
       (uVar4 = Map::Buildings::BuildingsState::getArmoryIDIfSpaceLeft
                          (&DAT_BuildingsState,buildingID,0x13,iVar7,1), uVar4 != 0)) {
      iVar8 = DAT_GameState.playerDataArray[iVar7].startResources[0x13];
      piVar1 = DAT_GameState.playerDataArray[iVar7].currentResources + 0x13;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[iVar7].startResources[0x13] = iVar8 + -1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceSpear;
      *piVar1 = *piVar1 + 1;
      DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown = 100;
      bVar10 = true;
    }
    if ((0 < DAT_GameState.playerDataArray[iVar7].startResources[0x14]) &&
       (uVar4 = Map::Buildings::BuildingsState::getArmoryIDIfSpaceLeft
                          (&DAT_BuildingsState,buildingID,0x14,iVar7,1), uVar4 != 0)) {
      iVar8 = DAT_GameState.playerDataArray[iVar7].startResources[0x14];
      piVar1 = DAT_GameState.playerDataArray[iVar7].currentResources + 0x14;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[iVar7].startResources[0x14] = iVar8 + -1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourcePike;
      *piVar1 = *piVar1 + 1;
      DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown = 100;
      bVar10 = true;
    }
    if ((0 < DAT_GameState.playerDataArray[iVar7].startResources[0x15]) &&
       (uVar4 = Map::Buildings::BuildingsState::getArmoryIDIfSpaceLeft
                          (&DAT_BuildingsState,buildingID,0x15,iVar7,1), uVar4 != 0)) {
      iVar8 = DAT_GameState.playerDataArray[iVar7].startResources[0x15];
      piVar1 = DAT_GameState.playerDataArray[iVar7].currentResources + 0x15;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[iVar7].startResources[0x15] = iVar8 + -1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceMace;
      *piVar1 = *piVar1 + 1;
      DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown = 100;
      bVar10 = true;
    }
    if ((0 < DAT_GameState.playerDataArray[iVar7].startResources[0x16]) &&
       (uVar4 = Map::Buildings::BuildingsState::getArmoryIDIfSpaceLeft
                          (&DAT_BuildingsState,buildingID,0x16,iVar7,1), uVar4 != 0)) {
      iVar8 = DAT_GameState.playerDataArray[iVar7].startResources[0x16];
      piVar1 = DAT_GameState.playerDataArray[iVar7].currentResources + 0x16;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[iVar7].startResources[0x16] = iVar8 + -1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceSword;
      *piVar1 = *piVar1 + 1;
      DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown = 100;
      bVar10 = true;
    }
    if ((0 < DAT_GameState.playerDataArray[iVar7].startResources[0x17]) &&
       (uVar4 = Map::Buildings::BuildingsState::getArmoryIDIfSpaceLeft
                          (&DAT_BuildingsState,buildingID,0x17,iVar7,1), uVar4 != 0)) {
      iVar8 = DAT_GameState.playerDataArray[iVar7].startResources[0x17];
      piVar1 = DAT_GameState.playerDataArray[iVar7].currentResources + 0x17;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[iVar7].startResources[0x17] = iVar8 + -1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceLeatherArmor;
      *piVar1 = *piVar1 + 1;
      DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown = 100;
      bVar10 = true;
    }
    if ((DAT_GameState.playerDataArray[iVar7].startResources[0x18] < 1) ||
       (uVar4 = Map::Buildings::BuildingsState::getArmoryIDIfSpaceLeft
                          (&DAT_BuildingsState,buildingID,0x18,iVar7,1), uVar4 == 0)) {
      if (!bVar10) goto LAB_00412a53;
    }
    else {
      DAT_GameState.playerDataArray[iVar7].startResources[0x18] =
           DAT_GameState.playerDataArray[iVar7].startResources[0x18] + -1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceIronArmor;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[iVar7].currentResources[0x18] = 1;
      DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown = 100;
    }
    Map::Buildings::BuildingsState::countPlayerResources(&DAT_BuildingsState,iVar7);
  }
LAB_00412a53:
  uVar4 = Map::Buildings::BuildingsState::computeResourceSumForBuilding
                    (&DAT_BuildingsState,buildingID);
  if ((int)uVar4 < 10) {
    DAT_GameState.playerDataArray[iVar7].isArmouryAlmostFilledUp = 0;
  }
  sVar3 = DAT_BuildingsState.buildings[buildingID].owner;
  if ((DAT_GameState.mapAndTime.playerTeams[sVar3] ==
       DAT_GameState.mapAndTime.playerTeams[DAT_GameSynchronyState.currentPlayerSlotID]) ||
     ((DAT_GameSynchronyState.currentPlayerFullIDArray[sVar3] == -1 &&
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
  bVar10 = DAT_GameSynchronyState.currentGameMode == GM_SOLITARY;
  DAT_BuildingsState.buildings[buildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 0;
  DAT_BuildingsState.buildings[buildingID].field29_0x5c = 0;
  DAT_BuildingsState.buildings[buildingID].shouldRenderSomeOverlay = 0;
  DAT_BuildingsState.buildings[buildingID].field37_0x7c = 0;
  DAT_BuildingsState.buildings[buildingID].field39_0x84 = 0;
  local_20 = DAT_BuildingsState.buildings[buildingID].resourceCrossbow;
  local_1c = DAT_BuildingsState.buildings[buildingID].resourceSpear;
  local_18 = DAT_BuildingsState.buildings[buildingID].resourcePike;
  iVar7 = DAT_BuildingsState.buildings[buildingID].resourceBow;
  local_14 = DAT_BuildingsState.buildings[buildingID].resourceMace;
  local_10 = DAT_BuildingsState.buildings[buildingID].resourceSword;
  local_8 = DAT_BuildingsState.buildings[buildingID].resourceLeatherArmor;
  local_c = DAT_BuildingsState.buildings[buildingID].resourceIronArmor;
  if (bVar10) {
    DAT_BuildingsState.buildings[buildingID].field36_0x78 = 0;
  }
  else {
    DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 1;
    piVar1 = &DAT_BuildingsState.buildings[buildingID].ownerFlagFrame;
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [DAT_BuildingsState.buildings[buildingID].ownerFlagFrame / 2] < '\x01') {
      DAT_BuildingsState.buildings[buildingID].ownerFlagFrame = 0;
    }
    DAT_BuildingsState.buildings[buildingID].field36_0x78 =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [DAT_BuildingsState.buildings[buildingID].ownerFlagFrame / 2];
  }
  if (DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive !=
      DAT_BuildingsState.buildings[buildingID].oldVisualActiveState) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
    buildingID = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  if (DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive != 0) {
    iVar8 = 1;
    DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 1;
    iVar9 = 0;
    do {
      iVar5 = 0;
      if (0 < iVar7) {
        iVar5 = iVar7;
      }
      cVar6 = 0 < iVar7;
      if (iVar5 < local_20) {
        cVar6 = '\x02';
        iVar5 = local_20;
      }
      if (iVar5 < local_1c) {
        cVar6 = '\x03';
        iVar5 = local_1c;
      }
      if (iVar5 < local_18) {
        cVar6 = '\x04';
        iVar5 = local_18;
      }
      if (iVar5 < local_14) {
        cVar6 = '\x05';
        iVar5 = local_14;
      }
      if (iVar5 < local_10) {
        cVar6 = '\x06';
        iVar5 = local_10;
      }
      if (iVar5 < local_c) {
        cVar6 = '\a';
        iVar5 = local_c;
      }
      if (iVar5 < local_8) {
        cVar6 = '\b';
        iVar5 = local_8;
      }
      else if (cVar6 == '\0') {
        return;
      }
      if (0x10 < iVar5) {
        iVar5 = 0x10;
      }
      if (cVar6 == '\x01') {
        iVar7 = iVar7 - iVar5;
        iVar8 = iVar5 + 0x20;
      }
      else if (cVar6 == '\x02') {
        local_20 = local_20 - iVar5;
        iVar8 = iVar5 + 0x30;
      }
      else if (cVar6 == '\x03') {
        local_1c = local_1c - iVar5;
        iVar8 = iVar5 + 0x40;
      }
      else if (cVar6 == '\x04') {
        local_18 = local_18 - iVar5;
        iVar8 = iVar5 + 0x50;
      }
      else if (cVar6 == '\x05') {
        local_14 = local_14 - iVar5;
        iVar8 = iVar5 + 0x60;
      }
      else if (cVar6 == '\x06') {
        local_10 = local_10 - iVar5;
        iVar8 = iVar5 + 0x70;
      }
      else if (cVar6 == '\a') {
        local_c = local_c - iVar5;
        iVar8 = iVar5;
      }
      else if (cVar6 == '\b') {
        local_8 = local_8 - iVar5;
        iVar8 = iVar5 + 0x80;
      }
      if (iVar9 == 0) {
        DAT_BuildingsState.buildings[buildingID].field29_0x5c = iVar8;
      }
      else if (iVar9 == 1) {
        DAT_BuildingsState.buildings[buildingID].shouldRenderSomeOverlay = iVar8;
      }
      else if (iVar9 == 2) {
        DAT_BuildingsState.buildings[buildingID].field37_0x7c = iVar8;
      }
      else if (iVar9 == 3) {
        DAT_BuildingsState.buildings[buildingID].field39_0x84 = iVar8;
      }
      iVar9 = iVar9 + 1;
    } while (iVar9 < 4);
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


// ================= _HoldStrong::Global::UpdatePoleturnersWorkshop @ 004138d0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdatePoleturnersWorkshop(void)

{
  int *piVar1;
  short *psVar2;
  short sVar3;
  short sVar4;
  ResourceTypeShort RVar5;
  UnitStateShort UVar6;
  byte bVar7;
  int iVar8;
  int buildingID;
  int iVar9;
  bool bVar10;
  
  sVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  bVar10 = false;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field165_0x1c2 = 1;
  sVar4 = DAT_BuildingsState.buildings[buildingID].workers[0];
  piVar1 = &DAT_GameState.playerDataArray[sVar3].countFletchersPoleturners;
  *piVar1 = *piVar1 + 1;
  DAT_BuildingsState.buildings[buildingID].renderAnimation = (ushort)(sVar4 != 0);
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
  RVar5 = DAT_BuildingsState.buildings[buildingID].producedItemTypeNext;
  if (RVar5 == RT_SPEAR) {
    sVar3 = DAT_BuildingsState.buildings[buildingID].state;
    if (sVar3 == 0) {
      if ((DAT_BuildingsState.buildings[buildingID].animationActive != 0) &&
         ((((sVar3 = DAT_BuildingsState.buildings[buildingID].animationIndex, sVar3 == 7 ||
            (sVar3 == 0x27)) || (sVar3 == 0x4a)) ||
          (((sVar3 == 0x6a || (sVar3 == 0x8c)) || (sVar3 == 0xaf)))))) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                   (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_POLE_TURN);
        buildingID = DAT_CurrentBuildingID;
      }
      iVar9 = buildingID * 0x32c;
      sVar3 = DAT_BuildingsState.buildings[buildingID].animationIndex;
      if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
        bVar7 = DAT_BuildingDefinedData.field78_0x54cc[sVar3];
      }
      else {
        bVar7 = DAT_BuildingDefinedData.field79_0x555c[sVar3];
      }
      if ('\0' < (char)bVar7) {
        DAT_BuildingsState.buildings[buildingID].animationFrame = (char)bVar7 + 0x5e;
      }
      bVar10 = '\0' >= (char)bVar7;
      sVar3 = DAT_BuildingsState.buildings[buildingID].animationIndex;
      if (sVar3 == 0) {
        DAT_BuildingsState.buildings[buildingID].animationFrame = 0;
        DAT_BuildingsState.buildings[buildingID].field66_0xbe = 0x1f;
      }
      else if (sVar3 < 0x1e) {
        psVar2 = &DAT_BuildingsState.buildings[buildingID].field66_0xbe;
        *psVar2 = *psVar2 + -1;
      }
      else {
        DAT_BuildingsState.buildings[buildingID].field66_0xbe = 0;
      }
    }
    else {
      if (sVar3 != 1) goto LAB_00413cb2;
      bVar7 = DAT_BuildingDefinedData.field80_0x55a4
              [DAT_BuildingsState.buildings[buildingID].animationIndex];
      if ('\0' < (char)bVar7) {
        DAT_BuildingsState.buildings[buildingID].animationFrame = (char)bVar7 + 0x5e;
      }
      bVar10 = (char)bVar7 < '\x01';
      DAT_BuildingsState.buildings[buildingID].field66_0xbe =
           DAT_BuildingsState.buildings[buildingID].animationIndex;
    }
    if (bVar10) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].animationIndex + iVar9) = 0;
      sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                        iVar9 + -8);
      if (sVar3 == 0) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 1;
      }
      else {
        bVar10 = sVar3 == 1;
LAB_00413c9c:
        if (bVar10) {
          piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].field13_0x28 + iVar9);
          *piVar1 = *piVar1 + 1;
          *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].field14_0x2c + iVar9) = 1;
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 0;
        }
      }
    }
  }
  else if (RVar5 == RT_PIKE) {
    sVar3 = DAT_BuildingsState.buildings[buildingID].state;
    if (sVar3 == 0) {
      bVar7 = DAT_BuildingDefinedData.field74_0x5364
              [DAT_BuildingsState.buildings[buildingID].animationIndex];
      if ('\0' < (char)bVar7) {
        DAT_BuildingsState.buildings[buildingID].animationFrame = (int)(char)bVar7;
      }
      bVar10 = (char)bVar7 < '\x01';
      sVar3 = DAT_BuildingsState.buildings[buildingID].animationIndex;
      if (sVar3 == 0) {
        DAT_BuildingsState.buildings[buildingID].animationFrame = 0;
        DAT_BuildingsState.buildings[buildingID].field66_0xbe = 0x1f;
      }
      else if (sVar3 < 0x1e) {
        psVar2 = &DAT_BuildingsState.buildings[buildingID].field66_0xbe;
        *psVar2 = *psVar2 + -1;
      }
      else {
        if (DAT_BuildingsState.buildings[buildingID].animationFrame != 0x3d) goto LAB_00413c50;
        psVar2 = &DAT_BuildingsState.buildings[buildingID].field66_0xbe;
        *psVar2 = *psVar2 + 1;
      }
    }
    else if ((sVar3 == 1) || (sVar3 == 2)) {
      if ((DAT_BuildingsState.buildings[buildingID].animationActive != 0) &&
         ((sVar3 = DAT_BuildingsState.buildings[buildingID].animationIndex, sVar3 == 2 ||
          (sVar3 == 0x30)))) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                   (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_POLE_GRIND);
        buildingID = DAT_CurrentBuildingID;
      }
      iVar9 = buildingID * 0x32c;
      sVar3 = DAT_BuildingsState.buildings[buildingID].animationIndex;
      if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
        bVar7 = DAT_BuildingDefinedData.field75_0x53bc[sVar3];
      }
      else {
        bVar7 = DAT_BuildingDefinedData.field76_0x5484[sVar3];
      }
      if ('\0' < (char)bVar7) {
        DAT_BuildingsState.buildings[buildingID].animationFrame = (char)bVar7 + 0x3d;
      }
      bVar10 = '\0' >= (char)bVar7;
      if (DAT_BuildingsState.buildings[buildingID].animationIndex < 0x20) {
        psVar2 = &DAT_BuildingsState.buildings[buildingID].field66_0xbe;
        *psVar2 = *psVar2 + -1;
      }
      else {
LAB_00413c50:
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -0x62) = 0;
      }
    }
    else {
      if (sVar3 != 3) goto LAB_00413cb2;
      if ((char)DAT_BuildingDefinedData.field77_0x54a8
                [DAT_BuildingsState.buildings[buildingID].animationIndex] < '\x01') {
        DAT_BuildingsState.buildings[buildingID].field66_0xbe =
             DAT_BuildingsState.buildings[buildingID].animationIndex;
        bVar10 = true;
      }
      else {
        DAT_BuildingsState.buildings[buildingID].animationFrame =
             (char)DAT_BuildingDefinedData.field77_0x54a8
                   [DAT_BuildingsState.buildings[buildingID].animationIndex] + 0x3d;
        DAT_BuildingsState.buildings[buildingID].field66_0xbe =
             DAT_BuildingsState.buildings[buildingID].animationIndex;
      }
    }
    if (bVar10) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].animationIndex + iVar9) = 0;
      sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                        iVar9 + -8);
      if (sVar3 == 0) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 1;
      }
      else if (sVar3 == 1) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 2;
      }
      else {
        if (sVar3 != 2) {
          bVar10 = sVar3 == 3;
          goto LAB_00413c9c;
        }
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 3;
      }
    }
  }
LAB_00413cb2:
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
    UVar6 = DAT_UnitsState.units[iVar8].state.generic;
    if (UVar6 == US_FIRE_WEAPONUnk) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar9) = 1;
      goto LAB_00413d10;
    }
    if (UVar6 == US_AIM_WEAPONUnk) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar9) = 1;
      goto LAB_00413d10;
    }
  }
  *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar9) = 0;
LAB_00413d10:
  Map::Buildings::BuildingsState::updateVisuallyActiveState(&DAT_BuildingsState,buildingID);
  if (*(short *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar9) !=
      *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                iVar9 + -0x52)) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,DAT_CurrentBuildingID);
    iVar9 = DAT_CurrentBuildingID * 0x32c;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  bVar10 = DAT_GameSynchronyState.currentGameMode == GM_SOLITARY;
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar9) = 1;
  if (bVar10) {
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


// ================= _HoldStrong::Global::UpdateIronMine @ 0041cc70 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateIronMine(void)

{
  int *piVar1;
  byte bVar2;
  short sVar3;
  int iVar4;
  int iVar5;
  bool bVar6;
  bool bVar7;
  int iVar8;
  
  iVar4 = DAT_CurrentBuildingID;
  piVar1 = &DAT_GameState.playerDataArray[DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner]
            .countIronMines;
  *piVar1 = *piVar1 + 1;
  DAT_BuildingsState.buildings[iVar4].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar4].displayOwnerFlag = 1;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar4);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar4 = DAT_CurrentBuildingID;
  iVar5 = DAT_CurrentBuildingID * 0x32c;
  piVar1 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field28_0x58;
  *piVar1 = *piVar1 + 1;
  if (DAT_BuildingsState.buildings[iVar4].field28_0x58 < 2) {
    return;
  }
  DAT_BuildingsState.buildings[iVar4].field28_0x58 = 0;
  if (DAT_BuildingsState.buildings[iVar4].workers[0] == 0) {
    DAT_BuildingsState.buildings[iVar4].state = 0;
    DAT_BuildingsState.buildings[iVar4].campgroundVclock = 0;
    DAT_BuildingsState.buildings[iVar4].field20_0x38 = 0;
  }
  else {
    sVar3 = DAT_BuildingsState.buildings[iVar4].state;
    if (sVar3 == 0) {
      piVar1 = &DAT_BuildingsState.buildings[iVar4].campgroundVclock;
      *piVar1 = *piVar1 + 1;
      bVar7 = (char)DAT_BuildingDefinedData.field119_0x629c
                    [DAT_BuildingsState.buildings[iVar4].campgroundVclock] < '\0';
      bVar6 = DAT_BuildingDefinedData.field119_0x629c
              [DAT_BuildingsState.buildings[iVar4].campgroundVclock] == 0;
LAB_0041ce0a:
      if (bVar6 || bVar7) {
LAB_0041ce10:
        *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar5) = 0;
        sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                          iVar5 + -8);
        if (sVar3 == 0) {
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -8) = 1;
        }
        else if (sVar3 == 1) {
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -8) = 2;
        }
        else if (sVar3 == 2) {
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -8) = 3;
        }
        else if (sVar3 == 3) {
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -8) = 4;
        }
        else if (sVar3 == 4) {
          if (*(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                        iVar5 + -6) == 1) {
            *(undefined2 *)
             ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -8) = 5
            ;
          }
        }
        else {
          if (sVar3 == 5) {
            iVar8 = *(int *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                            iVar5 + -0x48);
          }
          else {
            if (sVar3 != 6) goto LAB_0041ceb6;
            iVar8 = *(int *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                            iVar5 + -0x48);
          }
          iVar4 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                            (&DAT_BuildingsState,iVar4,iVar8,RT_IRON);
          *(ushort *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -8) =
               (iVar4 < 7) - 1 & 6;
        }
      }
    }
    else {
      if (sVar3 == 1) {
        piVar1 = &DAT_BuildingsState.buildings[iVar4].campgroundVclock;
        *piVar1 = *piVar1 + 1;
        bVar7 = (char)DAT_BuildingDefinedData.field121_0x6344
                      [DAT_BuildingsState.buildings[iVar4].campgroundVclock] < '\0';
        bVar6 = DAT_BuildingDefinedData.field121_0x6344
                [DAT_BuildingsState.buildings[iVar4].campgroundVclock] == 0;
        goto LAB_0041ce0a;
      }
      if (sVar3 == 2) {
        piVar1 = &DAT_BuildingsState.buildings[iVar4].campgroundVclock;
        *piVar1 = *piVar1 + 1;
        bVar7 = (char)DAT_BuildingDefinedData.field120_0x62f4
                      [DAT_BuildingsState.buildings[iVar4].campgroundVclock] < '\0';
        bVar6 = DAT_BuildingDefinedData.field120_0x62f4
                [DAT_BuildingsState.buildings[iVar4].campgroundVclock] == 0;
        goto LAB_0041ce0a;
      }
      if (sVar3 == 3) {
        iVar5 = DAT_BuildingsState.buildings[iVar4].campgroundVclock;
        if ((((iVar5 == 0) || (iVar5 == 0x18)) || (iVar5 == 0x30)) || (iVar5 == 0x48)) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar4].x,
                     (int)(short)DAT_BuildingsState.buildings[iVar4].y,FX_IRON_PULL);
          iVar4 = DAT_CurrentBuildingID;
        }
        iVar5 = iVar4 * 0x32c;
        piVar1 = &DAT_BuildingsState.buildings[iVar4].campgroundVclock;
        *piVar1 = *piVar1 + 1;
        bVar7 = (char)DAT_BuildingDefinedData.field122_0x651c
                      [DAT_BuildingsState.buildings[iVar4].campgroundVclock] < '\0';
        bVar6 = DAT_BuildingDefinedData.field122_0x651c
                [DAT_BuildingsState.buildings[iVar4].campgroundVclock] == 0;
        goto LAB_0041ce0a;
      }
      if (sVar3 == 4) goto LAB_0041ce10;
      if (sVar3 == 5) {
        piVar1 = &DAT_BuildingsState.buildings[iVar4].campgroundVclock;
        *piVar1 = *piVar1 + 1;
        bVar7 = (char)DAT_BuildingDefinedData.field123_0x658c
                      [DAT_BuildingsState.buildings[iVar4].campgroundVclock] < '\0';
        bVar6 = DAT_BuildingDefinedData.field123_0x658c
                [DAT_BuildingsState.buildings[iVar4].campgroundVclock] == 0;
        goto LAB_0041ce0a;
      }
      if (sVar3 == 6) {
        piVar1 = &DAT_BuildingsState.buildings[iVar4].campgroundVclock;
        *piVar1 = *piVar1 + 1;
        bVar7 = (char)DAT_BuildingDefinedData.field124_0x65f4
                      [DAT_BuildingsState.buildings[iVar4].campgroundVclock] < '\0';
        bVar6 = DAT_BuildingDefinedData.field124_0x65f4
                [DAT_BuildingsState.buildings[iVar4].campgroundVclock] == 0;
        goto LAB_0041ce0a;
      }
    }
LAB_0041ceb6:
    sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                      iVar5 + -8);
    if (sVar3 == 0) {
      *(int *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar5) =
           (int)(char)DAT_BuildingDefinedData.field119_0x629c
                      [*(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar5)];
    }
    else if (sVar3 == 1) {
      *(int *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar5) =
           (char)DAT_BuildingDefinedData.field121_0x6344
                 [*(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar5)] + 0x76;
    }
    else if (sVar3 == 2) {
      iVar4 = (int)(char)DAT_BuildingDefinedData.field120_0x62f4
                         [*(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar5)];
LAB_0041cf6f:
      *(int *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar5) = iVar4;
    }
    else if (sVar3 == 3) {
      *(int *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar5) =
           (char)DAT_BuildingDefinedData.field122_0x651c
                 [*(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar5)] + 0x26;
    }
    else if (sVar3 == 4) {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar5) = 0x3b;
    }
    else if (sVar3 == 5) {
      *(int *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar5) =
           (char)DAT_BuildingDefinedData.field123_0x658c
                 [*(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar5)] + 0x3a;
    }
    else if (sVar3 == 6) {
      iVar4 = (char)DAT_BuildingDefinedData.field124_0x65f4
                    [*(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar5)] +
              0x4e;
      goto LAB_0041cf6f;
    }
  }
  if (*(short *)((int)DAT_BuildingsState.buildings[0].workers + iVar5) == 0) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -4) = 0;
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field26_0x50 + iVar5) = 0;
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field22_0x40 + iVar5) = 0;
  }
  else {
    sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                      iVar5 + -4);
    if (sVar3 == 0) {
LAB_0041cfdc:
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field26_0x50 + iVar5) = 0;
      sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                        iVar5 + -4);
      if (sVar3 == 0) {
        if ((*(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                       iVar5 + -8) == 3) &&
           (*(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar5) == 0x50)) {
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -4) = 1;
        }
      }
      else if (sVar3 == 1) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -4) = 2;
      }
      else if (sVar3 == 2) {
        if (*(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                      iVar5 + -8) == 0) {
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -4) = 3;
        }
      }
      else if (sVar3 == 3) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -4) = 0;
      }
    }
    else if (sVar3 == 1) {
      piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].field26_0x50 + iVar5);
      *piVar1 = *piVar1 + 1;
      bVar2 = DAT_BuildingDefinedData.field125_0x66ac
              [*(int *)((int)&DAT_BuildingsState.buildings[0].field26_0x50 + iVar5)];
LAB_0041cfda:
      if ((char)bVar2 < '\x01') goto LAB_0041cfdc;
    }
    else {
      if (sVar3 == 2) goto LAB_0041cfdc;
      if (sVar3 == 3) {
        piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].field26_0x50 + iVar5);
        *piVar1 = *piVar1 + 1;
        bVar2 = DAT_BuildingDefinedData.field126_0x66c4
                [*(int *)((int)&DAT_BuildingsState.buildings[0].field26_0x50 + iVar5)];
        goto LAB_0041cfda;
      }
    }
    sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                      iVar5 + -4);
    if (sVar3 == 0) {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field22_0x40 + iVar5) = 0;
    }
    else if (sVar3 == 1) {
      *(int *)((int)&DAT_BuildingsState.buildings[0].field22_0x40 + iVar5) =
           (char)DAT_BuildingDefinedData.field125_0x66ac
                 [*(int *)((int)&DAT_BuildingsState.buildings[0].field26_0x50 + iVar5)] + 0x32;
    }
    else if (sVar3 == 2) {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field22_0x40 + iVar5) = 0;
    }
    else if (sVar3 == 3) {
      *(int *)((int)&DAT_BuildingsState.buildings[0].field22_0x40 + iVar5) =
           (char)DAT_BuildingDefinedData.field126_0x66c4
                 [*(int *)((int)&DAT_BuildingsState.buildings[0].field26_0x50 + iVar5)] + 0x32;
    }
  }
  if (*(short *)((int)DAT_BuildingsState.buildings[0].workers + iVar5) == 0) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -6) = 0;
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5) = 0;
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field21_0x3c + iVar5) = 0;
  }
  else {
    sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                      iVar5 + -6);
    if (sVar3 == 0) {
      piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5);
      *piVar1 = *piVar1 + 1;
      bVar7 = (char)DAT_BuildingDefinedData.field127_0x66d0
                    [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5)] < '\0';
      bVar6 = DAT_BuildingDefinedData.field127_0x66d0
              [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5)] == 0;
LAB_0041d1f7:
      if (bVar6 || bVar7) {
        *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5) = 0;
        sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                          iVar5 + -6);
        if (sVar3 == 0) {
          if (*(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                        iVar5 + -8) == 4) {
            *(undefined2 *)
             ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -6) = 1
            ;
          }
        }
        else if (sVar3 == 1) {
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -6) = 2;
        }
        else if (sVar3 == 2) {
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -6) = 0;
        }
      }
    }
    else {
      if (sVar3 == 1) {
        if (*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5) == 0x14) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,
                     (int)*(short *)((int)DAT_BuildingsState.buildings[0].
                                          resourceArray_resourceTypePlus1 + iVar5 + -0x32),
                     (int)*(short *)((int)DAT_BuildingsState.buildings[0].
                                          resourceArray_resourceTypePlus1 + iVar5 + -0x30),
                     FX_IRON_STRAIN);
        }
        if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field25_0x4c == 0x37) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x
                     ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,FX_IRON_DUMP
                    );
        }
        if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field25_0x4c == 0x41) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x
                     ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,
                     FX_IRON_LDUMP);
        }
        iVar4 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field25_0x4c;
        if (((iVar4 == 100) || (iVar4 == 0xbe)) || ((iVar4 == 0x118 || (iVar4 == 0x172)))) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x
                     ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,FX_IRON_BOIL
                    );
        }
        iVar4 = DAT_CurrentBuildingID;
        iVar5 = DAT_CurrentBuildingID * 0x32c;
        piVar1 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field25_0x4c;
        *piVar1 = *piVar1 + 1;
        bVar7 = (char)DAT_BuildingDefinedData.field128_0x670c
                      [DAT_BuildingsState.buildings[iVar4].field25_0x4c] < '\0';
        bVar6 = DAT_BuildingDefinedData.field128_0x670c
                [DAT_BuildingsState.buildings[iVar4].field25_0x4c] == 0;
        goto LAB_0041d1f7;
      }
      if (sVar3 == 2) {
        piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5);
        *piVar1 = *piVar1 + 1;
        bVar7 = (char)DAT_BuildingDefinedData.field129_0x68d0
                      [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5)] < '\0';
        bVar6 = DAT_BuildingDefinedData.field129_0x68d0
                [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5)] == 0;
        goto LAB_0041d1f7;
      }
    }
    sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                      iVar5 + -6);
    if (sVar3 == 0) {
      *(int *)((int)&DAT_BuildingsState.buildings[0].field21_0x3c + iVar5) =
           (char)DAT_BuildingDefinedData.field127_0x66d0
                 [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5)] + 0x7e;
    }
    else if (sVar3 == 1) {
      *(int *)((int)&DAT_BuildingsState.buildings[0].field21_0x3c + iVar5) =
           (char)DAT_BuildingDefinedData.field128_0x670c
                 [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5)] + 0x86;
    }
    else if (sVar3 == 2) {
      *(int *)((int)&DAT_BuildingsState.buildings[0].field21_0x3c + iVar5) =
           (char)DAT_BuildingDefinedData.field129_0x68d0
                 [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5)] + 0x86;
    }
    sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                      iVar5 + -6);
    if (sVar3 == 1) {
      bVar2 = DAT_BuildingDefinedData.field128_0x670c
              [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5)];
      if ((char)bVar2 < '\x04') {
        *(undefined1 *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar5 + -0x38)
             = 0x18;
      }
      else if ((char)bVar2 < '\b') {
        *(undefined1 *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar5 + -0x38)
             = 0x14;
      }
      else if ((char)bVar2 < '\f') {
        *(undefined1 *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar5 + -0x38)
             = 0x10;
      }
      else if ((char)bVar2 < '\x10') {
        *(undefined1 *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar5 + -0x38)
             = 0xc;
      }
      else if ((char)bVar2 < '\x14') {
        *(undefined1 *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar5 + -0x38)
             = 0x10;
      }
      else {
        *(char *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar5 + -0x38) =
             ('\x17' < (char)bVar2) * '\x04' + '\x14';
      }
    }
    else if (sVar3 == 2) {
      bVar2 = DAT_BuildingDefinedData.field129_0x68d0
              [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar5)];
      if ((char)bVar2 < '\x04') {
        *(undefined1 *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar5 + -0x38)
             = 0x18;
      }
      else if ((char)bVar2 < '\b') {
        *(undefined1 *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar5 + -0x38)
             = 0x14;
      }
      else if ((char)bVar2 < '\f') {
        *(undefined1 *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar5 + -0x38)
             = 0x10;
      }
      else if ((char)bVar2 < '\x10') {
        *(undefined1 *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar5 + -0x38)
             = 0xc;
      }
      else if ((char)bVar2 < '\x14') {
        *(undefined1 *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar5 + -0x38)
             = 0x10;
      }
      else {
        *(char *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar5 + -0x38) =
             ('\x17' < (char)bVar2) * '\x04' + '\x14';
      }
    }
  }
  if (*(short *)((int)DAT_BuildingsState.buildings[0].workers + iVar5) == 0) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -2) = 0;
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field27_0x54 + iVar5) = 0;
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field23_0x44 + iVar5) = 0;
    goto LAB_0041d47e;
  }
  sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                    iVar5 + -2);
  if (sVar3 == 0) {
LAB_0041d3f4:
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field27_0x54 + iVar5) = 0;
    iVar4 = DAT_CurrentBuildingID;
    sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                      iVar5 + -2);
    if (sVar3 == 0) {
      if (*(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                    iVar5 + -6) == 2) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -2) = 1;
      }
    }
    else if (sVar3 == 1) {
      *(undefined2 *)
       ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar5 + -2) = 0;
      Map::Buildings::BuildingsState::addResourceToStockpile
                (&DAT_BuildingsState,iVar4,
                 *(int *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                         iVar5 + -0x48),RT_IRON,1,8,1);
    }
  }
  else if (sVar3 == 1) {
    if (*(int *)((int)&DAT_BuildingsState.buildings[0].field27_0x54 + iVar5) == 0) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,
                 (int)*(short *)((int)DAT_BuildingsState.buildings[0].
                                      resourceArray_resourceTypePlus1 + iVar5 + -0x32),
                 (int)*(short *)((int)DAT_BuildingsState.buildings[0].
                                      resourceArray_resourceTypePlus1 + iVar5 + -0x30),FX_IRON_POUR)
      ;
    }
    iVar4 = DAT_CurrentBuildingID;
    iVar5 = DAT_CurrentBuildingID * 0x32c;
    piVar1 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field27_0x54;
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field130_0x68f4
              [DAT_BuildingsState.buildings[iVar4].field27_0x54] < '\x01') goto LAB_0041d3f4;
  }
  iVar5 = DAT_CurrentBuildingID * 0x32c;
  sVar3 = *(short *)((int)&DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField + 2);
  if (sVar3 == 0) {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field23_0x44 = 0;
  }
  else if (sVar3 == 1) {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field23_0x44 =
         (char)DAT_BuildingDefinedData.field130_0x68f4
               [DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field27_0x54] + 0x5e;
  }
LAB_0041d47e:
  iVar4 = *(int *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                  iVar5 + 0x18);
  if (iVar4 < 1) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field29_0x5c + iVar5) = 0;
  }
  else if (iVar4 < 8) {
    *(int *)((int)&DAT_BuildingsState.buildings[0].field29_0x5c + iVar5) = iVar4 + 0xa2;
  }
  else {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field29_0x5c + iVar5) = 0xaa;
  }
  if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar5) = 0;
    return;
  }
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar5) = 1;
  piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar5);
  *piVar1 = *piVar1 + 1;
  if ((char)DAT_BuildingDefinedData.field177_0x7e1c
            [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar5) / 2] < '\x01') {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar5) = 0;
  }
  *(int *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar5) =
       (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                  [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar5) / 2];
  return;
}


// ================= _HoldStrong::Global::UpdateQuarry @ 0041d510 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateQuarry(void)

{
  int *piVar1;
  short sVar2;
  ushort uVar3;
  ushort uVar4;
  bool bVar5;
  ushort uVar6;
  int iVar7;
  byte bVar8;
  byte bVar9;
  int buildingID;
  int iVar10;
  byte bVar11;
  bool bVar12;
  eSFX sfxOffsetInArray;
  
  iVar10 = DAT_CurrentBuildingID;
  uVar6 = (ushort)(byte)SEC_RNG.currentNumber2;
  bVar9 = (byte)SEC_RNG.currentNumber2 & 3;
  buildingID = (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].quarryStockpileID;
  piVar1 = &DAT_GameState.playerDataArray[DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner]
            .countStoneQuarries;
  *piVar1 = *piVar1 + 1;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar10);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar7 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar7].displayOwnerFlag = 1;
  piVar1 = &DAT_BuildingsState.buildings[iVar7].field28_0x58;
  *piVar1 = *piVar1 + 1;
  iVar10 = DAT_BuildingsState.buildings[iVar7].field28_0x58;
  if (1 < iVar10) {
    DAT_BuildingsState.buildings[iVar7].field28_0x58 = 0;
  }
  if ((iVar10 == 1) && (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY)) {
    return;
  }
  bVar11 = DAT_BuildingsState.buildings[iVar7].workers[0] != 0;
  sVar2 = DAT_BuildingsState.buildings[iVar7].workers[1];
  if (sVar2 != 0) {
    bVar11 = bVar11 + 1;
  }
  if (*(short *)&DAT_BuildingsState.buildings[iVar7].field_0x1bc != 0) {
    bVar11 = bVar11 + 1;
  }
  if (sVar2 == 0) {
    DAT_BuildingsState.buildings[iVar7].state = 0;
    DAT_BuildingsState.buildings[iVar7].campgroundVclock = 0;
    DAT_BuildingsState.buildings[iVar7].field20_0x38 = 0;
  }
  else if (bVar11 < 3) {
    DAT_BuildingsState.buildings[iVar7].state = 0;
    DAT_BuildingsState.buildings[iVar7].campgroundVclock = 0;
    DAT_BuildingsState.buildings[iVar7].field20_0x38 = 1;
  }
  else {
    sVar2 = DAT_BuildingsState.buildings[iVar7].state;
    if (sVar2 == 0) {
      DAT_BuildingsState.buildings[iVar7].campgroundVclock = 0;
      DAT_BuildingsState.buildings[iVar7].field20_0x38 = 1;
    }
    else {
      if (sVar2 == 1) {
        piVar1 = &DAT_BuildingsState.buildings[iVar7].campgroundVclock;
        *piVar1 = *piVar1 + 1;
        bVar8 = DAT_BuildingDefinedData.field97_0x5a70
                [DAT_BuildingsState.buildings[iVar7].campgroundVclock];
        if ((char)bVar8 < '\x01') {
          DAT_BuildingsState.buildings[iVar7].campgroundVclock = 0;
        }
        else {
          DAT_BuildingsState.buildings[iVar7].field20_0x38 = (int)(char)bVar8;
        }
        bVar5 = (char)bVar8 < '\x01';
        if (DAT_BuildingsState.buildings[iVar7].campgroundVclock == 1) {
          sfxOffsetInArray = FX_PULLER_LOWER;
          goto LAB_0041d7b3;
        }
      }
      else {
        if (sVar2 == 2) {
          DAT_BuildingsState.buildings[iVar7].campgroundVclock = 0;
          DAT_BuildingsState.buildings[iVar7].field20_0x38 = 0x21;
          goto LAB_0041d7da;
        }
        if (sVar2 == 3) {
          piVar1 = &DAT_BuildingsState.buildings[iVar7].campgroundVclock;
          *piVar1 = *piVar1 + 1;
          bVar8 = DAT_BuildingDefinedData.field98_0x5a8c
                  [DAT_BuildingsState.buildings[iVar7].campgroundVclock];
          if ((char)bVar8 < '\x01') {
            DAT_BuildingsState.buildings[iVar7].campgroundVclock = 0;
          }
          else {
            DAT_BuildingsState.buildings[iVar7].field20_0x38 = (char)bVar8 + 1;
          }
          bVar5 = (char)bVar8 < '\x01';
          if (DAT_BuildingsState.buildings[iVar7].campgroundVclock == 3) {
            Audio::SFX::SFXState::playSFXAtLocation
                      (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar7].x,
                       (int)(short)DAT_BuildingsState.buildings[iVar7].y,FX_PULLER_STRAIN);
          }
          if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].campgroundVclock == 0x38) {
            uVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y;
            uVar4 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x;
            sfxOffsetInArray = FX_PULLER_IMPACT;
LAB_0041d7c3:
            Audio::SFX::SFXState::playSFXAtLocation
                      (&DAT_SFXState,(int)(short)uVar4,(int)(short)uVar3,sfxOffsetInArray);
          }
        }
        else {
          if (sVar2 == 4) {
            DAT_BuildingsState.buildings[iVar7].campgroundVclock = 0;
            DAT_BuildingsState.buildings[iVar7].field20_0x38 = 0x12;
            goto LAB_0041d7da;
          }
          if (sVar2 == 5) {
            piVar1 = &DAT_BuildingsState.buildings[iVar7].campgroundVclock;
            *piVar1 = *piVar1 + 1;
            bVar8 = DAT_BuildingDefinedData.field99_0x5acc
                    [DAT_BuildingsState.buildings[iVar7].campgroundVclock];
            if ((char)bVar8 < '\x01') {
              DAT_BuildingsState.buildings[iVar7].campgroundVclock = 0;
            }
            else {
              DAT_BuildingsState.buildings[iVar7].field20_0x38 = (char)bVar8 + 1;
            }
            bVar5 = (char)bVar8 < '\x01';
            if (DAT_BuildingsState.buildings[iVar7].campgroundVclock == 1) {
              sfxOffsetInArray = FX_PULLER_ROCK;
LAB_0041d7b3:
              uVar3 = DAT_BuildingsState.buildings[iVar7].y;
              uVar4 = DAT_BuildingsState.buildings[iVar7].x;
              goto LAB_0041d7c3;
            }
          }
          else {
            if (sVar2 != 6) goto LAB_0041d875;
            piVar1 = &DAT_BuildingsState.buildings[iVar7].campgroundVclock;
            *piVar1 = *piVar1 + 1;
            bVar8 = DAT_BuildingDefinedData.field100_0x5ae0
                    [DAT_BuildingsState.buildings[iVar7].campgroundVclock];
            if ((char)bVar8 < '\x01') {
              DAT_BuildingsState.buildings[iVar7].campgroundVclock = 0;
            }
            else {
              DAT_BuildingsState.buildings[iVar7].field20_0x38 = (char)bVar8 + 1;
            }
            bVar5 = (char)bVar8 < '\x01';
            if (DAT_BuildingsState.buildings[iVar7].campgroundVclock == 1) {
              sfxOffsetInArray = FX_PULLER_RETURN;
              goto LAB_0041d7b3;
            }
          }
        }
      }
      if (!bVar5) goto LAB_0041d875;
    }
LAB_0041d7da:
    sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].state;
    if (sVar2 == 0) {
      if ((short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField == 7) {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].state = 1;
      }
    }
    else if (sVar2 == 1) {
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].state = 2;
    }
    else if (sVar2 == 2) {
      if ((short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField == 9) {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].state = 3;
      }
    }
    else if (sVar2 == 3) {
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].state = 4;
    }
    else if (sVar2 == 4) {
      if (*(short *)((int)&DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField + 2)
          == 0) {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].state = 5;
      }
    }
    else if (sVar2 == 5) {
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].state = 6;
    }
    else if (sVar2 == 6) {
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].state = 0;
    }
  }
LAB_0041d875:
  iVar10 = DAT_CurrentBuildingID;
  iVar7 = DAT_CurrentBuildingID * 0x32c;
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field117_0x11a;
  if (sVar2 == 0) {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field25_0x4c = 0;
    DAT_BuildingsState.buildings[iVar10].field21_0x3c = 0x7a;
LAB_0041d999:
    sVar2 = DAT_BuildingsState.buildings[iVar10].field117_0x11a;
    if (sVar2 == 0) {
      if ((short)DAT_BuildingsState.buildings[iVar10].killingPitField == 7) {
        DAT_BuildingsState.buildings[iVar10].field117_0x11a = 1;
      }
    }
    else if (sVar2 == 1) {
      DAT_BuildingsState.buildings[iVar10].field117_0x11a = 2;
    }
    else if (sVar2 == 2) {
      if ((short)DAT_BuildingsState.buildings[iVar10].killingPitField == 9) {
        DAT_BuildingsState.buildings[iVar10].field117_0x11a = 3;
      }
    }
    else if (sVar2 == 3) {
      DAT_BuildingsState.buildings[iVar10].field117_0x11a = 4;
    }
    else if (sVar2 == 4) {
      if (*(short *)((int)&DAT_BuildingsState.buildings[iVar10].killingPitField + 2) == 0) {
        DAT_BuildingsState.buildings[iVar10].field117_0x11a = 5;
      }
    }
    else if (sVar2 == 5) {
      DAT_BuildingsState.buildings[iVar10].field117_0x11a = 6;
    }
    else if (sVar2 == 6) {
      DAT_BuildingsState.buildings[iVar10].field117_0x11a = 0;
    }
  }
  else if (sVar2 == 1) {
    piVar1 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field25_0x4c;
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field101_0x5af8
              [DAT_BuildingsState.buildings[iVar10].field25_0x4c] < '\x01') goto LAB_0041d993;
    DAT_BuildingsState.buildings[iVar10].field21_0x3c =
         (char)DAT_BuildingDefinedData.field101_0x5af8
               [DAT_BuildingsState.buildings[iVar10].field25_0x4c] + 0x3d;
  }
  else {
    if (sVar2 == 2) {
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field25_0x4c = 0;
      DAT_BuildingsState.buildings[iVar10].field21_0x3c = 0x55;
      goto LAB_0041d999;
    }
    if (sVar2 == 3) {
      piVar1 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field25_0x4c;
      *piVar1 = *piVar1 + 1;
      if ((char)DAT_BuildingDefinedData.field102_0x5b14
                [DAT_BuildingsState.buildings[iVar10].field25_0x4c] < '\x01') goto LAB_0041d993;
      DAT_BuildingsState.buildings[iVar10].field21_0x3c =
           (char)DAT_BuildingDefinedData.field102_0x5b14
                 [DAT_BuildingsState.buildings[iVar10].field25_0x4c] + 0x53;
    }
    else {
      if (sVar2 == 4) {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field25_0x4c = 0;
        DAT_BuildingsState.buildings[iVar10].field21_0x3c = 0x66;
        goto LAB_0041d999;
      }
      if (sVar2 == 5) {
        piVar1 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field25_0x4c;
        *piVar1 = *piVar1 + 1;
        if ((char)DAT_BuildingDefinedData.PTR_SomeAnimationNumbersUnk
                  [DAT_BuildingsState.buildings[iVar10].field25_0x4c] < '\x01') {
LAB_0041d993:
          DAT_BuildingsState.buildings[iVar10].field25_0x4c = 0;
          goto LAB_0041d999;
        }
        DAT_BuildingsState.buildings[iVar10].field21_0x3c =
             (char)DAT_BuildingDefinedData.PTR_SomeAnimationNumbersUnk
                   [DAT_BuildingsState.buildings[iVar10].field25_0x4c] + 0x66;
      }
      else if (sVar2 == 6) {
        piVar1 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field25_0x4c;
        *piVar1 = *piVar1 + 1;
        if ((char)DAT_BuildingDefinedData.field104_0x5b64
                  [DAT_BuildingsState.buildings[iVar10].field25_0x4c] < '\x01') goto LAB_0041d993;
        DAT_BuildingsState.buildings[iVar10].field21_0x3c =
             (char)DAT_BuildingDefinedData.field104_0x5b64
                   [DAT_BuildingsState.buildings[iVar10].field25_0x4c] + 0x6c;
      }
    }
  }
  bVar5 = false;
  if (DAT_BuildingsState.buildings[iVar10].workers[0] == 0) {
    *(undefined2 *)&DAT_BuildingsState.buildings[iVar10].killingPitField = 0;
    DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
    DAT_BuildingsState.buildings[iVar10].field22_0x40 = 0;
  }
  else if (bVar11 < 3) {
    *(undefined2 *)&DAT_BuildingsState.buildings[iVar10].killingPitField = 0;
    DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
    DAT_BuildingsState.buildings[iVar10].field22_0x40 = 0x7b;
  }
  else {
    sVar2 = (short)DAT_BuildingsState.buildings[iVar10].killingPitField;
    if (sVar2 == 0) {
      piVar1 = &DAT_BuildingsState.buildings[iVar10].field26_0x50;
      *piVar1 = *piVar1 + 1;
      bVar8 = DAT_BuildingDefinedData.field105_0x5b84
              [DAT_BuildingsState.buildings[iVar10].field26_0x50];
      if ((char)bVar8 < '\x01') {
        DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
        goto LAB_0041ddf4;
      }
LAB_0041da9f:
      DAT_BuildingsState.buildings[iVar10].field22_0x40 = (char)bVar8 + 0x7a;
    }
    else {
      if (sVar2 == 1) {
        piVar1 = &DAT_BuildingsState.buildings[iVar10].field26_0x50;
        *piVar1 = *piVar1 + 1;
        if ('\0' < (char)DAT_BuildingDefinedData.field106_0x5b94
                         [DAT_BuildingsState.buildings[iVar10].field26_0x50]) {
          DAT_BuildingsState.buildings[iVar10].field22_0x40 =
               (char)DAT_BuildingDefinedData.field106_0x5b94
                     [DAT_BuildingsState.buildings[iVar10].field26_0x50] + 0x7a;
          goto LAB_0041ded2;
        }
        DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
      }
      else if (sVar2 == 2) {
        piVar1 = &DAT_BuildingsState.buildings[iVar10].field26_0x50;
        *piVar1 = *piVar1 + 1;
        bVar8 = DAT_BuildingDefinedData.field107_0x5bd4
                [DAT_BuildingsState.buildings[iVar10].field26_0x50];
        if ('\0' < (char)bVar8) goto LAB_0041da9f;
        DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
      }
      else {
        if (sVar2 == 3) {
          piVar1 = &DAT_BuildingsState.buildings[iVar10].field26_0x50;
          *piVar1 = *piVar1 + 1;
          if ((char)DAT_BuildingDefinedData.field108_0x5c44
                    [DAT_BuildingsState.buildings[iVar10].field26_0x50] < '\x01') {
            DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
            bVar5 = true;
            bVar12 = false;
          }
          else {
            DAT_BuildingsState.buildings[iVar10].field22_0x40 =
                 (char)DAT_BuildingDefinedData.field108_0x5c44
                       [DAT_BuildingsState.buildings[iVar10].field26_0x50] + 0x86;
            bVar12 = DAT_BuildingsState.buildings[iVar10].field26_0x50 == 1;
          }
LAB_0041dcd4:
          if (bVar12) {
            Audio::SFX::SFXState::playSFXAtLocation
                      (&DAT_SFXState,
                       (int)*(short *)((int)DAT_BuildingsState.buildings[0].
                                            resourceArray_resourceTypePlus1 + iVar7 + -0x32),
                       (int)*(short *)((int)DAT_BuildingsState.buildings[0].
                                            resourceArray_resourceTypePlus1 + iVar7 + -0x30),
                       FX_PRYER_LEVER);
          }
        }
        else {
          if (sVar2 == 4) {
            piVar1 = &DAT_BuildingsState.buildings[iVar10].field26_0x50;
            *piVar1 = *piVar1 + 1;
            bVar8 = DAT_BuildingDefinedData.field109_0x5c58
                    [DAT_BuildingsState.buildings[iVar10].field26_0x50];
            if ((char)bVar8 < '\x01') {
              DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
            }
            else {
              DAT_BuildingsState.buildings[iVar10].field22_0x40 = (char)bVar8 + 0x86;
            }
            bVar5 = (char)bVar8 < '\x01';
            if (DAT_BuildingsState.buildings[iVar10].field26_0x50 == 1) {
              Audio::SFX::SFXState::playSFXAtLocation
                        (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar10].x,
                         (int)(short)DAT_BuildingsState.buildings[iVar10].y,FX_PRYER_LEVER);
            }
            iVar7 = DAT_CurrentBuildingID * 0x32c;
            bVar12 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field26_0x50 == 0x17;
            goto LAB_0041dcd4;
          }
          if (sVar2 == 5) {
            piVar1 = &DAT_BuildingsState.buildings[iVar10].field26_0x50;
            *piVar1 = *piVar1 + 1;
            bVar8 = DAT_BuildingDefinedData.field110_0x5c80
                    [DAT_BuildingsState.buildings[iVar10].field26_0x50];
            if ((char)bVar8 < '\x01') {
              DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
            }
            else {
              DAT_BuildingsState.buildings[iVar10].field22_0x40 = (char)bVar8 + 0x86;
            }
            bVar5 = (char)bVar8 < '\x01';
            if (DAT_BuildingsState.buildings[iVar10].field26_0x50 == 1) {
              Audio::SFX::SFXState::playSFXAtLocation
                        (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar10].x,
                         (int)(short)DAT_BuildingsState.buildings[iVar10].y,FX_PRYER_LEVER);
            }
            if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field26_0x50 == 0x17) {
              Audio::SFX::SFXState::playSFXAtLocation
                        (&DAT_SFXState,
                         (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x,
                         (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,
                         FX_PRYER_LEVER);
            }
            iVar7 = DAT_CurrentBuildingID * 0x32c;
            bVar12 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field26_0x50 == 0x2d;
            goto LAB_0041dcd4;
          }
          if (sVar2 == 6) {
            piVar1 = &DAT_BuildingsState.buildings[iVar10].field26_0x50;
            *piVar1 = *piVar1 + 1;
            bVar8 = DAT_BuildingDefinedData.field111_0x5cbc
                    [DAT_BuildingsState.buildings[iVar10].field26_0x50];
            if ((char)bVar8 < '\x01') {
              DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
            }
            else {
              DAT_BuildingsState.buildings[iVar10].field22_0x40 = (char)bVar8 + 0x86;
            }
            bVar5 = (char)bVar8 < '\x01';
            if (DAT_BuildingsState.buildings[iVar10].field26_0x50 == 0x18) {
              Audio::SFX::SFXState::playSFXAtLocation
                        (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar10].x,
                         (int)(short)DAT_BuildingsState.buildings[iVar10].y,FX_PRYER_LEVER);
            }
            iVar7 = DAT_CurrentBuildingID * 0x32c;
            bVar12 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field26_0x50 == 0x38;
            goto LAB_0041dcd4;
          }
          if (sVar2 == 7) {
            DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
            DAT_BuildingsState.buildings[iVar10].field22_0x40 = 0x8d;
            goto LAB_0041ddf4;
          }
          if (sVar2 == 8) {
            piVar1 = &DAT_BuildingsState.buildings[iVar10].field26_0x50;
            *piVar1 = *piVar1 + 1;
            if ((char)DAT_BuildingDefinedData.field112_0x5d04
                      [DAT_BuildingsState.buildings[iVar10].field26_0x50] < '\x01') {
              DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
              goto LAB_0041ddf4;
            }
            DAT_BuildingsState.buildings[iVar10].field22_0x40 =
                 (char)DAT_BuildingDefinedData.field112_0x5d04
                       [DAT_BuildingsState.buildings[iVar10].field26_0x50] + 0x8d;
            goto LAB_0041ded2;
          }
          if (sVar2 == 9) {
            piVar1 = &DAT_BuildingsState.buildings[iVar10].field26_0x50;
            *piVar1 = *piVar1 + 1;
            if ((char)DAT_BuildingDefinedData.field113_0x5d1c
                      [DAT_BuildingsState.buildings[iVar10].field26_0x50] < '\x01') {
              DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
              goto LAB_0041ddf4;
            }
            DAT_BuildingsState.buildings[iVar10].field22_0x40 =
                 (char)DAT_BuildingDefinedData.field113_0x5d1c
                       [DAT_BuildingsState.buildings[iVar10].field26_0x50] + 0xa5;
            goto LAB_0041ded2;
          }
          if (sVar2 == 10) {
            piVar1 = &DAT_BuildingsState.buildings[iVar10].field26_0x50;
            *piVar1 = *piVar1 + 1;
            if ((char)DAT_BuildingDefinedData.field114_0x5d5c
                      [DAT_BuildingsState.buildings[iVar10].field26_0x50] < '\x01') {
              DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
              goto LAB_0041ddf4;
            }
            DAT_BuildingsState.buildings[iVar10].field22_0x40 =
                 (char)DAT_BuildingDefinedData.field114_0x5d5c
                       [DAT_BuildingsState.buildings[iVar10].field26_0x50] + 0xb9;
            goto LAB_0041ded2;
          }
          if (sVar2 != 0xb) goto LAB_0041ded2;
          piVar1 = &DAT_BuildingsState.buildings[iVar10].field26_0x50;
          *piVar1 = *piVar1 + 1;
          bVar5 = 9 < DAT_BuildingsState.buildings[iVar10].field26_0x50;
          if (bVar5) {
            DAT_BuildingsState.buildings[iVar10].field26_0x50 = 0;
          }
          DAT_BuildingsState.buildings[iVar10].field22_0x40 = 0xbf;
        }
        if (!bVar5) goto LAB_0041ded2;
      }
LAB_0041ddf4:
      iVar10 = DAT_CurrentBuildingID;
      sVar2 = (short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField;
      if (sVar2 < 3) {
        *(ushort *)&DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField =
             (uVar6 & 3) + 3;
      }
      else if (sVar2 < 7) {
        *(undefined2 *)&DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField = 7;
      }
      else if (sVar2 < 8) {
        if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field117_0x11a == 2) {
          *(undefined2 *)&DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField = 8;
        }
      }
      else if (sVar2 < 9) {
        *(undefined2 *)&DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField = 9;
      }
      else if (sVar2 < 10) {
        *(undefined2 *)&DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField = 10;
      }
      else if (sVar2 < 0xb) {
        *(undefined2 *)&DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField = 0xb;
      }
      else if ((sVar2 < 0xc) &&
              (iVar7 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                                 (&DAT_BuildingsState,buildingID,
                                  DAT_BuildingsState.buildings[buildingID].uid,RT_STONE),
              iVar7 < 0x2f)) {
        if (bVar9 == 0) {
          *(undefined2 *)&DAT_BuildingsState.buildings[iVar10].killingPitField = 0;
        }
        else {
          *(ushort *)&DAT_BuildingsState.buildings[iVar10].killingPitField =
               2 - (ushort)((uVar6 & 3) != 1);
        }
      }
    }
  }
LAB_0041ded2:
  iVar10 = DAT_CurrentBuildingID;
  if (*(short *)&DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field_0x1bc == 0) {
    *(undefined2 *)((int)&DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField + 2) =
         0;
    DAT_BuildingsState.buildings[iVar10].field27_0x54 = 0;
    DAT_BuildingsState.buildings[iVar10].field23_0x44 = 0;
    goto LAB_0041e1d9;
  }
  if (bVar11 < 3) {
    *(undefined2 *)((int)&DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField + 2) =
         0;
    DAT_BuildingsState.buildings[iVar10].field27_0x54 = 0;
    DAT_BuildingsState.buildings[iVar10].field23_0x44 = 0xc1;
    goto LAB_0041e1d9;
  }
  sVar2 = *(short *)((int)&DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField + 2);
  if (sVar2 == 0) {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field27_0x54 = 0;
    DAT_BuildingsState.buildings[iVar10].field23_0x44 = 0xc1;
  }
  else if (sVar2 == 1) {
    piVar1 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field27_0x54;
    *piVar1 = *piVar1 + 1;
    bVar9 = DAT_BuildingDefinedData.field115_0x5d6c
            [DAT_BuildingsState.buildings[iVar10].field27_0x54];
    if ((char)bVar9 < '\x01') {
      DAT_BuildingsState.buildings[iVar10].field27_0x54 = 0;
    }
    else {
      DAT_BuildingsState.buildings[iVar10].field23_0x44 = (char)bVar9 + 0xc1;
    }
    if (DAT_BuildingsState.buildings[iVar10].field27_0x54 == 0x2a) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar10].x,
                 (int)(short)DAT_BuildingsState.buildings[iVar10].y,FX_MASON_CHIP);
      iVar10 = DAT_CurrentBuildingID;
    }
    if (DAT_BuildingsState.buildings[iVar10].field27_0x54 == 0x34) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar10].x,
                 (int)(short)DAT_BuildingsState.buildings[iVar10].y,FX_MASON_CHIP);
      iVar10 = DAT_CurrentBuildingID;
    }
    if (DAT_BuildingsState.buildings[iVar10].field27_0x54 == 0x41) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar10].x,
                 (int)(short)DAT_BuildingsState.buildings[iVar10].y,FX_MASON_CRUMBLE);
      iVar10 = DAT_CurrentBuildingID;
    }
    if (DAT_BuildingsState.buildings[iVar10].field27_0x54 == 100) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar10].x,
                 (int)(short)DAT_BuildingsState.buildings[iVar10].y,FX_MASON_CHIP);
      iVar10 = DAT_CurrentBuildingID;
    }
    if (DAT_BuildingsState.buildings[iVar10].field27_0x54 == 0x73) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar10].x,
                 (int)(short)DAT_BuildingsState.buildings[iVar10].y,FX_MASON_CRUMBLE);
      iVar10 = DAT_CurrentBuildingID;
    }
    if (DAT_BuildingsState.buildings[iVar10].field27_0x54 == 0x8e) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar10].x,
                 (int)(short)DAT_BuildingsState.buildings[iVar10].y,FX_MASON_CHIP);
      iVar10 = DAT_CurrentBuildingID;
    }
    if (DAT_BuildingsState.buildings[iVar10].field27_0x54 == 0x96) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar10].x,
                 (int)(short)DAT_BuildingsState.buildings[iVar10].y,FX_MASON_CRUMBLE);
      iVar10 = DAT_CurrentBuildingID;
    }
    if ('\0' < (char)bVar9) goto LAB_0041e1d9;
  }
  else if (sVar2 == 2) {
    piVar1 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field27_0x54;
    *piVar1 = *piVar1 + 1;
    bVar9 = DAT_BuildingDefinedData.field116_0x5ee4
            [DAT_BuildingsState.buildings[iVar10].field27_0x54];
    if ('\0' < (char)bVar9) {
LAB_0041e140:
      DAT_BuildingsState.buildings[iVar10].field23_0x44 = (char)bVar9 + 0xc1;
      goto LAB_0041e1d9;
    }
    DAT_BuildingsState.buildings[iVar10].field27_0x54 = 0;
  }
  else if (sVar2 == 3) {
    piVar1 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field27_0x54;
    *piVar1 = *piVar1 + 1;
    bVar9 = DAT_BuildingDefinedData.field117_0x5fec
            [DAT_BuildingsState.buildings[iVar10].field27_0x54];
    if ('\0' < (char)bVar9) goto LAB_0041e140;
    DAT_BuildingsState.buildings[iVar10].field27_0x54 = 0;
  }
  else {
    if (sVar2 != 4) goto LAB_0041e1d9;
    piVar1 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field27_0x54;
    *piVar1 = *piVar1 + 1;
    bVar9 = DAT_BuildingDefinedData.field118_0x611c
            [DAT_BuildingsState.buildings[iVar10].field27_0x54];
    if ('\0' < (char)bVar9) goto LAB_0041e140;
    DAT_BuildingsState.buildings[iVar10].field27_0x54 = 0;
  }
  sVar2 = *(short *)((int)&DAT_BuildingsState.buildings[iVar10].killingPitField + 2);
  if (sVar2 == 0) {
    if (DAT_BuildingsState.buildings[iVar10].field117_0x11a == 6) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[iVar10].killingPitField + 2) = 1;
    }
  }
  else if (sVar2 < 5) {
    *(undefined2 *)((int)&DAT_BuildingsState.buildings[iVar10].killingPitField + 2) = 0;
    Map::Buildings::BuildingsState::addResourceToStockpile
              (&DAT_BuildingsState,buildingID,DAT_BuildingsState.buildings[buildingID].uid,RT_STONE,
               1,0x30,1);
    iVar10 = DAT_CurrentBuildingID;
  }
LAB_0041e1d9:
  if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
    DAT_BuildingsState.buildings[iVar10].field39_0x84 = 0;
    return;
  }
  piVar1 = &DAT_BuildingsState.buildings[iVar10].ownerFlagFrame;
  *piVar1 = *piVar1 + 1;
  if ((char)DAT_BuildingDefinedData.field177_0x7e1c
            [DAT_BuildingsState.buildings[iVar10].ownerFlagFrame / 2] < '\x01') {
    DAT_BuildingsState.buildings[iVar10].ownerFlagFrame = 0;
  }
  DAT_BuildingsState.buildings[iVar10].field39_0x84 =
       (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                  [DAT_BuildingsState.buildings[iVar10].ownerFlagFrame / 2];
  return;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::findQuarryPileThatIsCloseAndHasMostStone @ 00422400 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Map::Buildings::BuildingsState::findQuarryPileThatIsCloseAndHasMostStone
          (BuildingsState *this,int playerID,int x,int y,int unitID)

{
  int iVar1;
  int iVar2;
  int buildingID;
  BuildingTypeShort *pBVar3;
  int _maxValue;
  int _highestValueBuilding;
  
  buildingID = 1;
  _maxValue = 0;
  _highestValueBuilding = 0;
  iVar2 = 0;
  if (1 < DAT_BuildingsState.maxBuildingsCount) {
    pBVar3 = &DAT_BuildingsState.buildings[1].buildingType;
    do {
                    /* fixme */
      if ((((pBVar3[-1] == BLS_NORMAL) && (*pBVar3 == BT_QUARRYSTOCKPILE)) &&
          ((short)pBVar3[2] == playerID)) &&
         ((iVar2 = *(int *)(pBVar3 + 0x2f), 0 < iVar2 &&
          (iVar1 = buildingIsAccessible(&DAT_BuildingsState,buildingID,1), iVar1 != 0)))) {
        Navigation::DirectionAlgorithmState::setAxisBasedDistanceResult
                  (&DAT_DirectionAlgorithmState,x,y,(int)(short)pBVar3[0xe],(int)(short)pBVar3[0xf])
        ;
        iVar1 = 400 - DAT_DirectionAlgorithmState.distanceHigh;
        if ((DAT_UnitsState.units[unitID].field317_0x410 != 0) && (7 < iVar2)) {
          if (iVar2 < 0x29) {
            iVar1 = iVar1 + iVar2 / 2;
          }
          else {
            iVar1 = iVar1 + iVar2;
          }
        }
        if (_maxValue <= iVar1) {
          _maxValue = iVar1;
          _highestValueBuilding = buildingID;
        }
      }
      buildingID = buildingID + 1;
      pBVar3 = pBVar3 + 0x196;
      iVar2 = _highestValueBuilding;
    } while (buildingID < DAT_BuildingsState.maxBuildingsCount);
  }
  return iVar2;
}


// ================= _HoldStrong::Game::GameStateStructures::moveUnitAroundCampfire @ 004585f0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Game::GameStateStructures::moveUnitAroundCampfire
          (GameStateStructures *this,int unitID,int availablePeasants)

{
  short sVar1;
  short sVar2;
  int campfireID;
  short sVar3;
  short sVar4;
  int iVar5;
  
  iVar5 = (int)DAT_UnitsState.units[unitID].owner;
  campfireID = DAT_GameState.playerDataArray[iVar5].campground.id;
  if (0 < campfireID) {
    if ((DAT_BuildingsState.buildings[campfireID].owner == iVar5) &&
       (DAT_BuildingsState.buildings[campfireID].buildingType == BT_CAMPGROUND)) {
      DAT_UnitsState.units[unitID].workplaceBuildingUID =
           DAT_BuildingsState.buildings[campfireID].uid;
      DAT_UnitsState.units[unitID].workplaceBuildingID_1 = (short)campfireID;
      Map::Buildings::BuildingsState::determinePeasantSitPosition
                (&DAT_BuildingsState,campfireID,availablePeasants + -1);
      sVar4 = (short)DAT_BuildingsState.campfireSpotOrientation;
      sVar3 = (short)DAT_BuildingsState.campfireSpotY;
      DAT_UnitsState.units[unitID].targetX_2 = (short)DAT_BuildingsState.campfireSpotX;
      sVar1 = DAT_UnitsState.units[unitID].x;
      sVar2 = DAT_UnitsState.units[unitID].targetX_2;
      DAT_UnitsState.units[unitID].targetY_2 = sVar3;
      DAT_UnitsState.units[unitID].field41_0x56 = sVar4;
      if ((sVar1 == sVar2) &&
         (DAT_UnitsState.units[unitID].y == DAT_UnitsState.units[unitID].targetY_2)) {
        return 0;
      }
      return 1;
    }
  }
  return -1;
}


// ================= _HoldStrong::Game::GameStateStructures::updateFearFactorProductivity @ 00458ec0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Game::GameStateStructures::updateFearFactorProductivity(GameStateStructures *this)

{
  uint uVar1;
  int *piVar2;
  
  piVar2 = &DAT_GameState.playerDataArray[1].fearFactorProductivityUnk;
  do {
    uVar1 = piVar2[6];
    if ((int)uVar1 < -4) {
      *piVar2 = 0x96;
    }
    else if ((int)uVar1 < -3) {
      *piVar2 = 0x8c;
    }
    else if ((int)uVar1 < -2) {
      *piVar2 = 0x82;
    }
    else if ((int)uVar1 < -1) {
      *piVar2 = 0x78;
    }
    else if (uVar1 < 0x80000000) {
      if (uVar1 == 0) {
        *piVar2 = 100;
      }
      else if ((int)uVar1 < 2) {
        *piVar2 = 0x5a;
      }
      else if ((int)uVar1 < 3) {
        *piVar2 = 0x50;
      }
      else if ((int)uVar1 < 4) {
        *piVar2 = 0x46;
      }
      else {
        *piVar2 = ((4 < (int)uVar1) - 1 & 10) + 0x32;
      }
    }
    else {
      *piVar2 = 0x6e;
    }
    piVar2 = piVar2 + 0xe7d;
  } while ((int)piVar2 < 0x117e8a8);
  return;
}


// ================= _HoldStrong::Map::Units::UnitsState::calculateUnitMovementSpeed @ 0052f7e0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Units::UnitsState::calculateUnitMovementSpeed(UnitsState *this,int unitID)

{
  short *psVar1;
  ushort *puVar2;
  byte bVar3;
  short sVar4;
  BuildingTypeShort BVar5;
  uint uVar6;
  uint uVar7;
  int iVar8;
  int iVar9;
  int iVar10;
  uint uVar11;
  short sVar12;
  
  puVar2 = &DAT_UnitsState.units[unitID].field339_0x440;
  *puVar2 = *puVar2 + 1;
  uVar7 = (uint)DAT_UnitsState.units[unitID].field339_0x440;
  iVar8 = DAT_UnitsState.units[unitID].tile;
  iVar10 = (int)(short)DAT_TileMapState.BuildingLayer[iVar8];
  uVar6 = DAT_TileMapState.LogicLayer[iVar8];
  if (DAT_UnitsState.units[unitID].unknownCountdown_0x402 == 0) {
    if ((iVar10 == 0) && ((uVar6 & 0x10000500) == 0)) {
      if ((uVar7 + unitID & 7) != 0) {
        return;
      }
    }
    else if ((uVar7 + unitID & 3) != 0) {
      return;
    }
  }
  DAT_UnitsState.units[unitID].isMatchingSpeed = false;
  iVar9 = (int)(short)DAT_TileMapState.OrganismLayer[iVar8];
  uVar7 = uVar6 & 0x20000000;
  bVar3 = DAT_TileMapState.HeightLayer[iVar8];
  uVar11 = (uint)bVar3;
  if ((iVar9 != 0) && (iVar9 < 2000)) {
    DAT_LandscapeState.trees[iVar9].state = 3;
  }
  if ((uVar7 != 0) && ((DAT_TileMapState.MacroLayer[iVar8] & 0x3f) == 1)) {
    uVar7 = 0;
  }
  if ((DAT_TileMapState.LogicLayer[iVar8] & 0x40000000U) != 0) {
    uVar7 = 1;
  }
  if ((uVar6 & 0x800000) == 0) {
    sVar12 = DAT_UnitsState.units[unitID].terrainOrClimbHeight;
    iVar9 = (int)sVar12;
    if (iVar9 < (int)uVar11) {
      iVar9 = uVar11 - iVar9;
      if (iVar9 < 0x11) {
        if (iVar9 < 0xc) {
          if (iVar9 < 8) {
            if (iVar9 < 4) {
              if (iVar9 < 2) {
                sVar12 = sVar12 + 1;
                goto LAB_0052f9b5;
              }
              sVar4 = DAT_UnitsState.units[unitID].movementSpeed;
              DAT_UnitsState.units[unitID].terrainOrClimbHeight = sVar12 + 2;
              DAT_UnitsState.units[unitID].calculatedMovementSpeed = sVar4 + 1;
            }
            else {
              sVar4 = DAT_UnitsState.units[unitID].movementSpeed;
              DAT_UnitsState.units[unitID].terrainOrClimbHeight = sVar12 + 3;
              DAT_UnitsState.units[unitID].calculatedMovementSpeed = sVar4 + 3;
            }
          }
          else {
            sVar4 = DAT_UnitsState.units[unitID].movementSpeed;
            DAT_UnitsState.units[unitID].terrainOrClimbHeight = sVar12 + 4;
            DAT_UnitsState.units[unitID].calculatedMovementSpeed = sVar4 + 4;
            DAT_UnitsState.units[unitID].movementRunUpTime = 8;
          }
        }
        else {
          sVar4 = DAT_UnitsState.units[unitID].movementSpeed;
          DAT_UnitsState.units[unitID].terrainOrClimbHeight = sVar12 + 4;
          DAT_UnitsState.units[unitID].calculatedMovementSpeed = sVar4 + 5;
          DAT_UnitsState.units[unitID].movementRunUpTime = 0xc;
        }
      }
      else {
LAB_0052f8ee:
        sVar12 = DAT_UnitsState.units[unitID].movementSpeed;
        DAT_UnitsState.units[unitID].terrainOrClimbHeight = (ushort)bVar3;
        DAT_UnitsState.units[unitID].calculatedMovementSpeed = sVar12;
      }
    }
    else if ((int)uVar11 < iVar9) {
      iVar9 = iVar9 - uVar11;
      if (0x10 < iVar9) goto LAB_0052f8ee;
      if (iVar9 < 0xc) {
        if (iVar9 < 8) {
          if (3 < iVar9) {
            sVar12 = sVar12 + -2;
            goto LAB_0052f9b5;
          }
          DAT_UnitsState.units[unitID].terrainOrClimbHeight = sVar12 + -1;
        }
        else {
          sVar4 = DAT_UnitsState.units[unitID].movementSpeed;
          DAT_UnitsState.units[unitID].terrainOrClimbHeight = sVar12 + -3;
          DAT_UnitsState.units[unitID].calculatedMovementSpeed = sVar4;
        }
      }
      else {
        sVar12 = sVar12 + -4;
LAB_0052f9b5:
        sVar4 = DAT_UnitsState.units[unitID].movementSpeed;
        DAT_UnitsState.units[unitID].terrainOrClimbHeight = sVar12;
        DAT_UnitsState.units[unitID].calculatedMovementSpeed = sVar4;
      }
    }
    else if (DAT_UnitsState.units[unitID].isSelectable_OR_matchTime == 0) {
      DAT_UnitsState.units[unitID].calculatedMovementSpeed =
           DAT_UnitsState.units[unitID].movementSpeed;
    }
    else {
      iVar9 = (int)DAT_UnitsState.units[unitID].tribeID;
      sVar12 = DAT_UnitsState.units[unitID].movementSpeed;
      DAT_UnitsState.units[unitID].calculatedMovementSpeed = sVar12;
      if (iVar9 < 1) {
        DAT_UnitsState.units[unitID].calculatedMovementSpeed = sVar12;
      }
      else if (DAT_TribesState.tribes[iVar9].unitType == 0) {
        if (DAT_TribesState.tribes[iVar9].freeUnitSpeeds == 0) {
          sVar4 = DAT_TribesState.tribes[iVar9].movementSpeed;
          DAT_UnitsState.units[unitID].calculatedMovementSpeed = sVar4;
          if (sVar4 < sVar12) {
            DAT_UnitsState.units[unitID].calculatedMovementSpeed = sVar12;
          }
          DAT_UnitsState.units[unitID].isMatchingSpeed = true;
        }
        else {
          DAT_UnitsState.units[unitID].calculatedMovementSpeed = sVar12;
        }
      }
      else {
        DAT_UnitsState.units[unitID].calculatedMovementSpeed = sVar12;
      }
    }
  }
  else {
    DAT_UnitsState.units[unitID].calculatedMovementSpeed =
         DAT_UnitsState.units[unitID].movementSpeed;
  }
  if (uVar7 == 0) {
    bVar3 = DAT_UnitsState.units[unitID].negativeHeight;
    if ((uVar6 & 0x200000) != 0) {
      if ((char)bVar3 < '\x10') {
        DAT_UnitsState.units[unitID].negativeHeight = bVar3 + 4;
      }
      psVar1 = &DAT_UnitsState.units[unitID].calculatedMovementSpeed;
      *psVar1 = *psVar1 + 2;
      goto LAB_0052fb20;
    }
    if (bVar3 == 0) goto LAB_0052fb20;
    DAT_UnitsState.units[unitID].negativeHeight = bVar3 - 8;
    if ((char)(bVar3 - 8) < '\0') {
      DAT_UnitsState.units[unitID].negativeHeight = 0;
    }
  }
  else {
    bVar3 = DAT_UnitsState.units[unitID].negativeHeight;
    if ((char)bVar3 < '\x18') {
      DAT_UnitsState.units[unitID].negativeHeight = bVar3 + 4;
    }
    bVar3 = DAT_UnitsState.units[unitID].negativeHeight;
    if ('\x04' < (char)bVar3) {
      if ((char)bVar3 < '\n') {
        psVar1 = &DAT_UnitsState.units[unitID].calculatedMovementSpeed;
        *psVar1 = *psVar1 + 4;
      }
      else {
        psVar1 = &DAT_UnitsState.units[unitID].calculatedMovementSpeed;
        *psVar1 = *psVar1 + 6;
      }
      goto LAB_0052fb20;
    }
  }
  psVar1 = &DAT_UnitsState.units[unitID].calculatedMovementSpeed;
  *psVar1 = *psVar1 + 3;
LAB_0052fb20:
  DAT_UnitsState.units[unitID].field306_0x3ff = 0;
  if ((DAT_TileMapState.LogicLayer[iVar8] & 8) != 0) {
    TroopValueState::registerSpottedEnemyTile(&DAT_TroopValueState,iVar8);
  }
  if (iVar10 != 0) {
    BVar5 = DAT_BuildingsState.buildings[iVar10].buildingType;
    if ((0x28 < (short)BVar5) && ((short)BVar5 < 0x2d)) {
      iVar8 = (int)DAT_UnitsState.units[unitID].owner;
      DAT_UnitsState.units[unitID].field306_0x3ff = 1;
      if (((DAT_BuildingsState.buildings[iVar10].owner != iVar8) &&
          (((DAT_UnitsState.units[unitID].dying == 0 &&
            (DAT_UnitsState.units[unitID].logicalState == ULS_NORMAL)) && (iVar8 != 0)))) &&
         (DAT_GameSynchronyState.currentPlayerFullIDArray[iVar8] == -1)) {
        DAT_TroopValueState.attackInfo.field128058_0x469dc =
             DAT_TroopValueState.attackInfo.field128058_0x469dc + 1;
      }
    }
  }
  return;
}


// ================= _HoldStrong::Global::IncrementAndOptionalUpdateAVValueRelated @ 00530b40 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __cdecl
_HoldStrong::Global::IncrementAndOptionalUpdateAVValueRelated(int unitID,BOOLEnum updateAV)

{
  int *piVar1;
  short *psVar2;
  int iVar3;
  uint uVar4;
  
                    /* workerIndex */
  psVar2 = DAT_UnitsState.units[unitID].manningEngineerRef +
           DAT_UnitsState.units[unitID].working * 2 + -0x16;
                    /* workTimer */
  *(int *)psVar2 = *(int *)psVar2 + 1;
  if (updateAV != FALSE) {
    DAT_UnitsState.units[unitID].av = 0;
    DAT_UnitsState.units[unitID].av = DAT_UnitsState.units[unitID].workTimer;
    uVar4 = (uint)(0 < DAT_UnitsState.units[unitID].workTimer);
    piVar1 = &DAT_UnitsState.units[unitID].av;
    *piVar1 = *piVar1 + DAT_UnitsState.units[unitID].workRelatedA;
    if (0 < DAT_UnitsState.units[unitID].workRelatedA) {
      uVar4 = uVar4 + 1;
    }
    iVar3 = DAT_UnitsState.units[unitID].av + DAT_UnitsState.units[unitID].workRelatedB;
    DAT_UnitsState.units[unitID].av = iVar3;
    if (0 < DAT_UnitsState.units[unitID].workRelatedB) {
      uVar4 = uVar4 + 1;
    }
    iVar3 = iVar3 + DAT_UnitsState.units[unitID].workRelatedC;
    DAT_UnitsState.units[unitID].av = iVar3;
    if (0 < DAT_UnitsState.units[unitID].workRelatedC) {
      uVar4 = uVar4 + 1;
    }
    if (uVar4 != 0) {
      DAT_UnitsState.units[unitID].av = iVar3 / (int)uVar4;
    }
    psVar2 = &DAT_UnitsState.units[unitID].working;
    *psVar2 = *psVar2 + 1;
    if (3 < DAT_UnitsState.units[unitID].working) {
      DAT_UnitsState.units[unitID].working = 0;
    }
                    /* workerindex */
    psVar2 = DAT_UnitsState.units[unitID].manningEngineerRef +
             DAT_UnitsState.units[unitID].working * 2 + -0x16;
                    /* go to next worktimer value */
                    /* workTimer */
    psVar2[0] = 0;
    psVar2[1] = 0;
  }
  return;
}


// ================= _HoldStrong::Global::ConsiderHavingABreakNowUnk @ 00530c40 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

BOOLEnum __cdecl _HoldStrong::Global::ConsiderHavingABreakNowUnk(int unitID,UnitState nextUnitState)

{
  short sVar1;
  int iVar2;
  int iVar3;
  short sVar4;
  
  if (DAT_UnitsState.units[unitID].destinationNeeded != DNE_DESTINATION_NEEDED) {
    return FALSE;
  }
  iVar2 = DAT_GameState.playerDataArray[DAT_UnitsState.units[unitID].owner].
          fearFactorProductivityUnk;
  if ((iVar2 < 100) && (iVar3 = DAT_UnitsState.units[unitID].av, 100 < iVar3)) {
    sVar4 = (short)(((100 - iVar2) * iVar3) / 100);
    sVar1 = DAT_UnitsState.units[unitID].banked;
    DAT_UnitsState.units[unitID].target = sVar4;
    if (sVar1 < sVar4) {
      DAT_UnitsState.units[unitID].cachedState = (undefined2)nextUnitState;
      DAT_UnitsState.units[unitID].idle = sVar1;
      DAT_UnitsState.units[unitID].field170_0x2fe = 0;
      DAT_UnitsState.units[unitID].state.generic = US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk;
      return TRUE;
    }
    DAT_UnitsState.units[unitID].banked = sVar1 - sVar4;
  }
  return FALSE;
}


// ================= _HoldStrong::Global::SetStateToFreetimeWalking @ 00530cf0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

undefined4 __cdecl
_HoldStrong::Global::SetStateToFreetimeWalking(int unitID,int shouldFindNewGoodThing,int param_3)

{
  short *psVar1;
  short sVar2;
  
  if ((DAT_UnitsState.units[unitID].field170_0x2fe == 1) &&
     (psVar1 = &DAT_UnitsState.units[unitID].idle, *psVar1 = *psVar1 + 1,
     shouldFindNewGoodThing != 0)) {
    psVar1 = &DAT_UnitsState.units[unitID].substate;
    *psVar1 = *psVar1 + 1;
    sVar2 = DAT_UnitsState.units[unitID].substate;
    DAT_UnitsState.units[unitID].animationCycleNumber = 0;
    if (param_3 <= sVar2) {
      DAT_UnitsState.units[unitID].substate = 0;
    }
    DAT_UnitsState.units[unitID].state.generic = US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk;
    return 1;
  }
  return 0;
}


// ================= _HoldStrong::Global::ComputeGoodsProduced @ 00530d70 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* example: param_2 = 3, param_3 = 1 for apple farm
   decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __cdecl _HoldStrong::Global::ComputeGoodsProduced(int unitID,int goodsCount,BOOLEnum boost)

{
  short sVar1;
  int iVar2;
  
  iVar2 = DAT_GameState.playerDataArray[DAT_UnitsState.units[unitID].owner].
          fearFactorProductivityUnk;
  DAT_UnitsState.units[unitID].productivityDiv100 = 0;
                    /* if productivity less than 101, set it to 100. I guess because decreased
                       productivity level (80%) means units take more breaks, not produce less than
                       100% level. */
  if (iVar2 < 0x65) {
    iVar2 = 100;
  }
  if ((DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) && (boost != FALSE)) {
                    /* boost productivity by +50 in skirmish modes */
    iVar2 = iVar2 + 0x32;
  }
  iVar2 = ((iVar2 + -100) * goodsCount * 100) / 100 +
          (int)DAT_UnitsState.units[unitID].productivityMod100;
  sVar1 = (short)(iVar2 / 100);
  DAT_UnitsState.units[unitID].productivityDiv100 = sVar1;
                    /* for example, if production was 150%, then 50% extra goods were produced, but
                       0.5 goods do not exist, so this bonus is stored in this variable (in
                       percentage form: 50%), and added next time around. Assuming goodsCount = 1,
                       productivity = 150, this produces the production pattern: [1, 2, 1, 2, 1, 2]
                        */
  DAT_UnitsState.units[unitID].productivityMod100 = (short)(iVar2 % 100);
  return sVar1 + goodsCount;
}


// ================= _HoldStrong::Map::Units::UnitsState::hasUnitReachedDestination @ 005339a0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

BOOLEnum __thiscall
_HoldStrong::Map::Units::UnitsState::hasUnitReachedDestination(UnitsState *this,int unitID)

{
  if ((DAT_UnitsState.units[unitID].tunnelerFinishedDigging == 0) &&
     ((DAT_UnitsState.units[unitID].climbDataID == 0 ||
      ((DAT_UnitsState.units[unitID].destinationX_2Unk == DAT_UnitsState.units[unitID].x &&
       (DAT_UnitsState.units[unitID].destinationY_2Unk == DAT_UnitsState.units[unitID].y)))))) {
    return TRUE;
  }
  return FALSE;
}


// ================= _HoldStrong::Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget @ 005343f0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

undefined4 __thiscall
_HoldStrong::Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
          (UnitsState *this,int unitID,int entryAngleUnk)

{
  int buildingID;
  int iVar1;
  
  buildingID = (int)DAT_UnitsState.units[unitID].workplaceBuildingID_1;
  if (DAT_BuildingsState.buildings[buildingID].uid ==
      DAT_UnitsState.units[unitID].workplaceBuildingUID) {
    iVar1 = Buildings::BuildingsState::buildingIsAccessible
                      (&DAT_BuildingsState,buildingID,entryAngleUnk);
    if (iVar1 != 0) {
      DAT_UnitsState.units[unitID].targetX_2 =
           DAT_BuildingsState.buildings[buildingID].buildingEntryX;
      DAT_UnitsState.units[unitID].targetY_2 =
           DAT_BuildingsState.buildings[buildingID].buildingEntryY;
      return 1;
    }
  }
  return 0;
}


// ================= _HoldStrong::Global::ConsiderTakingABreakUnk @ 0053cac0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

BOOLEnum __cdecl _HoldStrong::Global::ConsiderTakingABreakUnk(int unitID)

{
  BOOLEnum BVar1;
  
  BVar1 = ConsiderHavingABreakNowUnk(unitID,(int)(short)DAT_UnitsState.units[unitID].state.generic);
  return BVar1;
}


// ================= _HoldStrong::Global::SetRestingForUnit @ 00549b30 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

undefined4 __cdecl _HoldStrong::Global::SetRestingForUnit(int unitID)

{
  short *psVar1;
  short sVar2;
  short sVar3;
  short sVar4;
  UnitStateUnion UVar5;
  UnitStateShort UVar6;
  int iVar7;
  BOOLEnum BVar8;
  
  psVar1 = &DAT_UnitsState.units[unitID].idle;
  *psVar1 = *psVar1 + 1;
  sVar2 = DAT_UnitsState.units[unitID].idle;
  sVar3 = DAT_UnitsState.units[unitID].target;
  if (DAT_UnitsState.units[unitID].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
    sVar4 = DAT_UnitsState.units[unitID].owner;
    DAT_UnitsState.units[unitID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
    iVar7 = Map::Buildings::BuildingsState::pickARandomPositiveFearFactorBuilding
                      (&DAT_BuildingsState,(int)sVar4);
    if (iVar7 == 0) {
      DAT_UnitsState.units[unitID].state = (UnitStateUnion)DAT_UnitsState.units[unitID].cachedState;
      DAT_UnitsState.units[unitID].destinationNeeded = 2;
    }
    else {
      Map::Units::UnitsState::setDestinationForUnit
                (&DAT_UnitsState,unitID,(int)DAT_BuildingsState.buildings[iVar7].buildingEntryX,
                 (int)DAT_BuildingsState.buildings[iVar7].buildingEntryY,0);
    }
  }
  BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,unitID);
  if (BVar8 != FALSE) {
    if (sVar3 < sVar2) {
      sVar2 = DAT_UnitsState.units[unitID].idle;
      sVar3 = DAT_UnitsState.units[unitID].target;
      if (sVar3 < sVar2) {
        DAT_UnitsState.units[unitID].banked = sVar2 - sVar3;
      }
      UVar5 = (UnitStateUnion)DAT_UnitsState.units[unitID].cachedState;
      DAT_UnitsState.units[unitID].field170_0x2fe = 0;
      DAT_UnitsState.units[unitID].state = UVar5;
      DAT_UnitsState.units[unitID].destinationNeeded = 2;
      return 1;
    }
    UVar6 = DAT_UnitsState.units[unitID].field171_0x300;
    if ((0 < (short)UVar6) && (DAT_UnitsState.units[unitID].field170_0x2fe == 0)) {
      DAT_UnitsState.units[unitID].animationCycleNumber = 0;
      DAT_UnitsState.units[unitID].state.generic = UVar6;
      DAT_UnitsState.units[unitID].field170_0x2fe = 1;
      return 0;
    }
    DAT_UnitsState.units[unitID].destinationNeeded = DNE_DESTINATION_NEEDED;
    DAT_UnitsState.units[unitID].field170_0x2fe = 0;
  }
  return 1;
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


