
// ================= _HoldStrong::Map::Buildings::BuildingsState::setBuildingInitialEntryTileTry @ 0040b5d0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Buildings::BuildingsState::setBuildingInitialEntryTileTry
          (BuildingsState *this,int buildingID,undefined4 param_2)

{
  short sVar1;
  BuildingTypeShort BVar2;
  int iVar3;
  
  sVar1 = DAT_BuildingsState.buildings[buildingID].buildingVariation;
  if (sVar1 == 0xf) {
    BVar2 = DAT_BuildingsState.buildings[buildingID].buildingType;
    iVar3 = 4;
    if ((BVar2 == BT_TUNNEL) || (BVar2 == BT_UNKNOWN4)) {
      iVar3 = 2;
    }
    if (BVar2 == BT_OXTETHER) {
      iVar3 = 4;
      goto LAB_0040b630;
    }
  }
  else {
    iVar3 = sVar1 + 4;
  }
  if (7 < iVar3) {
    iVar3 = iVar3 + -8;
  }
LAB_0040b630:
  BVar2 = DAT_BuildingsState.buildings[buildingID].buildingType;
  DAT_BuildingsState.buildings[buildingID].entranceAttemptTileIndex =
       (short)(iVar3 / 2) *
       ((short)DAT_BuildingsState.buildings[buildingID].widthOrHeight + (short)param_2 * 2);
  if (BVar2 == BT_OXTETHER) {
    DAT_BuildingsState.buildings[buildingID].entranceAttemptTileIndex = 9;
  }
  return;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::hasBuildingEntranceFlagForOrientation @ 0040b720 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

undefined4 __thiscall
_HoldStrong::Map::Buildings::BuildingsState::hasBuildingEntranceFlagForOrientation
          (BuildingsState *this,int buildingID)

{
  if (DAT_TileMapState.mapOrientation == 0) {
    if (DAT_BuildingsState.buildings[buildingID].field_0x281 != '\0') {
      return 1;
    }
  }
  else if (DAT_TileMapState.mapOrientation == 2) {
    if (DAT_BuildingsState.buildings[buildingID].field_0x282 != '\0') {
      return 1;
    }
  }
  else if (DAT_TileMapState.mapOrientation == 4) {
    if (DAT_BuildingsState.buildings[buildingID].field_0x283 != '\0') {
      return 1;
    }
  }
  else if ((DAT_TileMapState.mapOrientation == 6) &&
          (DAT_BuildingsState.buildings[buildingID].field_0x280 != '\0')) {
    return 1;
  }
  return 0;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::setupBuildingEntrancesOffset @ 0040ba10 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Map::Buildings::BuildingsState::setupBuildingEntrancesOffset
               (int param_1,int param_2,int param_3)

{
  switch(param_1) {
  case 1:
    DAT_BuildingsState.DAT_TempXOffset = DAT_BuildingDefinedData.field193_0x8da8[param_3].x;
    DAT_BuildingsState.DAT_TempYOffset = DAT_BuildingDefinedData.field193_0x8da8[param_3].y;
    break;
  case 2:
    DAT_BuildingsState.DAT_TempXOffset = DAT_BuildingDefinedData.field198_0x8dcc[param_3].x;
    DAT_BuildingsState.DAT_TempYOffset = DAT_BuildingDefinedData.field198_0x8dcc[param_3].y;
    break;
  case 3:
    DAT_BuildingsState.DAT_TempXOffset = DAT_BuildingDefinedData.field199_0x8e0c[param_3].x;
    DAT_BuildingsState.DAT_TempYOffset = DAT_BuildingDefinedData.field199_0x8e0c[param_3].y;
    break;
  case 4:
    DAT_BuildingsState.DAT_TempXOffset = DAT_BuildingDefinedData.field200_0x8e6c[param_3].x;
    DAT_BuildingsState.DAT_TempYOffset = DAT_BuildingDefinedData.field200_0x8e6c[param_3].y;
    break;
  case 5:
    DAT_BuildingsState.DAT_TempXOffset = DAT_BuildingDefinedData.field201_0x8eec[param_3].x;
    DAT_BuildingsState.DAT_TempYOffset = DAT_BuildingDefinedData.field201_0x8eec[param_3].y;
    break;
  case 6:
    DAT_BuildingsState.DAT_TempXOffset = DAT_BuildingDefinedData.field202_0x8f8c[param_3].x;
    DAT_BuildingsState.DAT_TempYOffset = DAT_BuildingDefinedData.field202_0x8f8c[param_3].y;
    break;
  case 7:
    DAT_BuildingsState.DAT_TempXOffset = DAT_BuildingDefinedData.field203_0x904c[param_3].x;
    DAT_BuildingsState.DAT_TempYOffset = DAT_BuildingDefinedData.field203_0x904c[param_3].y;
    break;
  case 8:
    DAT_BuildingsState.DAT_TempXOffset = DAT_BuildingDefinedData.field204_0x912c[param_3].x;
    DAT_BuildingsState.DAT_TempYOffset = DAT_BuildingDefinedData.field204_0x912c[param_3].y;
    break;
  case 9:
    DAT_BuildingsState.DAT_TempXOffset = DAT_BuildingDefinedData.field205_0x922c[param_3].x;
    DAT_BuildingsState.DAT_TempYOffset = DAT_BuildingDefinedData.field205_0x922c[param_3].y;
    break;
  case 10:
    DAT_BuildingsState.DAT_TempXOffset = DAT_BuildingDefinedData.field206_0x934c[param_3].x;
    DAT_BuildingsState.DAT_TempYOffset = DAT_BuildingDefinedData.field206_0x934c[param_3].y;
    break;
  case 0xb:
    DAT_BuildingsState.DAT_TempXOffset = DAT_BuildingDefinedData.field207_0x948c[param_3].x;
    DAT_BuildingsState.DAT_TempYOffset = DAT_BuildingDefinedData.field207_0x948c[param_3].y;
    break;
  case 0xc:
    DAT_BuildingsState.DAT_TempXOffset = DAT_BuildingDefinedData.field208_0x95ec[param_3].x;
    DAT_BuildingsState.DAT_TempYOffset = DAT_BuildingDefinedData.field208_0x95ec[param_3].y;
    break;
  case 0xd:
    DAT_BuildingsState.DAT_TempXOffset = DAT_BuildingDefinedData.field209_0x976c[param_3].x;
    DAT_BuildingsState.DAT_TempYOffset = DAT_BuildingDefinedData.field209_0x976c[param_3].y;
    break;
  default:
    DAT_BuildingsState.DAT_TempYOffset = 0;
    DAT_BuildingsState.DAT_TempXOffset = 0;
  }
  if (6 < (uint)((param_3 / param_1) * 2)) {
    if (((int)DAT_BuildingsState.DAT_TempXOffset < param_1) &&
       ((int)DAT_BuildingsState.DAT_TempYOffset < param_1)) {
      if (0x7fffffff < DAT_BuildingsState.DAT_TempXOffset) {
        DAT_BuildingsState.DAT_TempXOffset = (DAT_BuildingsState.DAT_TempXOffset - param_2) + 1;
        return;
      }
      if (0x7fffffff < DAT_BuildingsState.DAT_TempYOffset) {
        DAT_BuildingsState.DAT_TempYOffset = (DAT_BuildingsState.DAT_TempYOffset - param_2) + 1;
      }
    }
    return;
  }
                    /* WARNING: Could not recover jumptable at 0x0040bb77. Too many branches */
                    /* WARNING: Treating indirect jump as call */
  (*(code *)PTR_ARRAY_0040bc20[(param_3 / param_1) * 2])();
  return;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::determineBuildingEntranceFromKeepArea @ 0041ade0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

undefined4 __thiscall
_HoldStrong::Map::Buildings::BuildingsState::determineBuildingEntranceFromKeepArea
          (BuildingsState *this,int buildingID,int workerIndexPlus1,BOOLEnum flag)

{
  int size;
  short *psVar1;
  short *psVar2;
  ushort *puVar3;
  ushort *puVar4;
  short sVar5;
  Building *pBVar6;
  Building *pBVar7;
  BOOLEnum BVar8;
  int playerID;
  dword fromArea;
  int iVar9;
  int iVar10;
  int iVar11;
  int iVar12;
  uint uVar13;
  short sVar14;
  undefined8 uVar15;
  ushort *local_2c;
  int local_28;
  ushort *local_24;
  int _heightStep;
  
  BVar8 = flag;
  iVar12 = buildingID;
  playerID = (int)DAT_BuildingsState.buildings[buildingID].owner;
  fromArea = (dword)(short)DAT_TileMapState.PathConnectionLayer
                           [DAT_GameState.playerDataArray[playerID].campground.tileEntry];
  iVar9 = 0;
  local_28 = 0;
  _heightStep = 0x10;
  if (DAT_BuildingsState.buildings[buildingID].buildingType == BT_QUARRY) {
    _heightStep = 0x20;
  }
  size = DAT_BuildingsState.buildings[buildingID].widthOrHeight + flag * 2;
  iVar11 = DAT_BuildingDefinedData.DAT_BuildingAccessibleTilesCount[size];
  if (0 < iVar11) {
                    /* this modulates what angle is chosen or at least makes sure it doesn't
                       overflow */
    iVar9 = (int)(short)DAT_BuildingsState.buildings[buildingID].entranceAttemptTileIndex % iVar11;
    DAT_BuildingsState.buildings[buildingID].entranceAttemptTileIndex = (ushort)iVar9;
  }
  psVar1 = &DAT_BuildingsState.buildings[buildingID].buildingEntryX;
  iVar10 = (int)DAT_BuildingsState.buildings[buildingID].terrainHeightUnk;
  *psVar1 = 0;
  psVar2 = &DAT_BuildingsState.buildings[buildingID].buildingEntryY;
  *psVar2 = 0;
  flag = FALSE;
  sVar14 = (short)BVar8;
  if (0 < iVar11) {
    pBVar6 = DAT_BuildingsState.buildings + buildingID;
    pBVar7 = DAT_BuildingsState.buildings + buildingID;
                    /* todo: feat: set this value based on direction of keep */
    buildingID = iVar9;
    do {
                    /* offset is set here, for each try a different location is tried */
      setupBuildingEntrancesOffset(size,1,buildingID,0);
      iVar9 = ((*(int *)((int)&DAT_ViewportRenderState +
                        (((int)(short)pBVar6->y - BVar8) + DAT_BuildingsState.DAT_TempYOffset) * 0xc
                        + 0x188728) + (int)(short)pBVar7->x) - BVar8) +
              DAT_BuildingsState.DAT_TempXOffset;
      sVar5 = *(short *)((int)&DAT_TileMapState + iVar9 * 2 + 0x2029b0);
      uVar13 = (uint)*(byte *)((int)&DAT_TileMapState + iVar9 + 0x29fa30);
      if (sVar5 != 0) {
        uVar15 = getBuildingHeightForBuildingID((int)sVar5);
        iVar9 = (int)((ulonglong)uVar15 >> 0x20);
        uVar13 = uVar13 + (int)uVar15;
      }
      if (((((DAT_TileMapState.LogicLayer[iVar9] & 0x50501481U) == 0) &&
           (iVar10 <= (int)(_heightStep + uVar13))) && ((int)(uVar13 - _heightStep) <= iVar10)) &&
         ((((fromArea == 0 || ((int)(short)DAT_TileMapState.PathConnectionLayer[iVar9] == fromArea))
           || ((iVar9 = Navigation::PathFindingState::calculateCanPlayerUnitsNavigateToAreaFromArea
                                  (&DAT_PathFindingState,playerID,fromArea,
                                   (int)(short)DAT_TileMapState.PathConnectionLayer[iVar9],0),
               iVar9 != 0 ||
               (DAT_BuildingDefinedData.DAT_ABuildingTypeValueArray
                [(short)DAT_BuildingsState.buildings[iVar12].buildingType] != FALSE)))) &&
          (local_28 = local_28 + 1, workerIndexPlus1 <= local_28)))) goto LAB_0041b11e_done;
      buildingID = buildingID + 1;
      if (iVar11 <= buildingID) {
        buildingID = 0;
      }
      flag = flag + TRUE;
      iVar9 = buildingID;
    } while ((int)flag < iVar11);
  }
  buildingID = iVar9;
  iVar9 = DAT_BuildingDefinedData.DAT_BuildingAccessibleTilesCountForOneLarger[size];
  flag = FALSE;
  if (0 < iVar9) {
    do {
      setupNextCandidateLocationComputeOffsets2(&DAT_BuildingsState,size,1,buildingID,0);
      iVar11 = ((*(int *)((int)&DAT_ViewportRenderState +
                         (((int)(short)DAT_BuildingsState.buildings[iVar12].y - BVar8) +
                         DAT_BuildingsState.DAT_TempYOffset) * 0xc + 0x188728) +
                (int)(short)DAT_BuildingsState.buildings[iVar12].x) - BVar8) +
               DAT_BuildingsState.DAT_TempXOffset;
      sVar5 = *(short *)((int)&DAT_TileMapState + iVar11 * 2 + 0x2029b0);
      uVar13 = (uint)*(byte *)((int)&DAT_TileMapState + iVar11 + 0x29fa30);
      if (sVar5 != 0) {
        uVar15 = getBuildingHeightForBuildingID((int)sVar5);
        iVar11 = (int)((ulonglong)uVar15 >> 0x20);
        uVar13 = uVar13 + (int)uVar15;
      }
      if ((((DAT_TileMapState.LogicLayer[iVar11] & 0x50501481U) == 0) &&
          (iVar10 <= (int)(uVar13 + 0x10))) &&
         ((((int)(uVar13 - 0x10) <= iVar10 &&
           ((((fromArea == 0 ||
              ((int)(short)DAT_TileMapState.PathConnectionLayer[iVar11] == fromArea)) ||
             (iVar11 = Navigation::PathFindingState::calculateCanPlayerUnitsNavigateToAreaFromArea
                                 (&DAT_PathFindingState,playerID,fromArea,
                                  (int)(short)DAT_TileMapState.PathConnectionLayer[iVar11],0),
             iVar11 != 0)) ||
            (DAT_BuildingDefinedData.DAT_ABuildingTypeValueArray
             [(short)DAT_BuildingsState.buildings[iVar12].buildingType] != FALSE)))) &&
          (local_28 = local_28 + 1, workerIndexPlus1 <= local_28)))) {
LAB_0041b11e_done:
        local_24 = &DAT_BuildingsState.buildings[iVar12].x;
        local_2c = &DAT_BuildingsState.buildings[iVar12].y;
        *psVar1 = (*local_24 - sVar14) + (short)DAT_BuildingsState.DAT_TempXOffset;
        *psVar2 = (*local_2c - sVar14) + (short)DAT_BuildingsState.DAT_TempYOffset;
        return 1;
      }
      buildingID = buildingID + 1;
      if (iVar9 <= buildingID) {
        buildingID = 0;
      }
      flag = flag + TRUE;
    } while ((int)flag < iVar9);
  }
  iVar9 = DAT_BuildingDefinedData.DAT_BuildingAccessibleTilesCount[size];
  if (iVar9 < 1) {
    buildingID = 0;
  }
  else {
    buildingID = (int)(short)DAT_BuildingsState.buildings[iVar12].entranceAttemptTileIndex % iVar9;
    DAT_BuildingsState.buildings[iVar12].entranceAttemptTileIndex = (ushort)buildingID;
  }
  flag = FALSE;
  if (0 < iVar9) {
    puVar3 = &DAT_BuildingsState.buildings[iVar12].y;
    puVar4 = &DAT_BuildingsState.buildings[iVar12].x;
    do {
      setupBuildingEntrancesOffset(size,1,buildingID,0);
      iVar12 = ((*(int *)((int)&DAT_ViewportRenderState +
                         (((int)(short)*puVar3 - BVar8) + DAT_BuildingsState.DAT_TempYOffset) * 0xc
                         + 0x188728) + (int)(short)*puVar4) - BVar8) +
               DAT_BuildingsState.DAT_TempXOffset;
      sVar5 = *(short *)((int)&DAT_TileMapState + iVar12 * 2 + 0x2029b0);
      uVar13 = (uint)*(byte *)((int)&DAT_TileMapState + iVar12 + 0x29fa30);
      if (sVar5 != 0) {
        uVar15 = getBuildingHeightForBuildingID((int)sVar5);
        iVar12 = (int)((ulonglong)uVar15 >> 0x20);
        uVar13 = uVar13 + (int)uVar15;
      }
      if ((((DAT_TileMapState.LogicLayer[iVar12] & 0x50501481U) == 0) &&
          (iVar10 <= (int)(uVar13 + 0x10))) &&
         (((int)(uVar13 - 0x10) <= iVar10 &&
          ((DAT_TileMapState.PathConnectionLayer[iVar12] != 0 &&
           (local_28 = local_28 + 1, workerIndexPlus1 <= local_28)))))) {
        *psVar1 = (*puVar4 - sVar14) + (short)DAT_BuildingsState.DAT_TempXOffset;
        *psVar2 = (*puVar3 - sVar14) + (short)DAT_BuildingsState.DAT_TempYOffset;
        return 2;
      }
      buildingID = buildingID + 1;
      if (iVar9 <= buildingID) {
        buildingID = 0;
      }
      flag = flag + TRUE;
    } while ((int)flag < iVar9);
  }
  return 0;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::determineBuildingEntranceFromCustomArea @ 0041b2b0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

undefined4 __thiscall
_HoldStrong::Map::Buildings::BuildingsState::determineBuildingEntranceFromCustomArea
          (BuildingsState *this,int buildingID,int param_2,int param_3,int x,int y)

{
  int size;
  short *psVar1;
  short *psVar2;
  ushort *puVar3;
  ushort *puVar4;
  short sVar5;
  int playerID;
  dword fromArea;
  int iVar6;
  int iVar7;
  int iVar8;
  int iVar9;
  uint uVar10;
  short sVar11;
  undefined8 uVar12;
  int local_24;
  int local_18;
  
  iVar9 = buildingID;
  playerID = (int)DAT_BuildingsState.buildings[buildingID].owner;
  iVar6 = 0;
  fromArea = (dword)(short)DAT_TileMapState.PathConnectionLayer
                           [DAT_ViewportRenderState.translationMatrix[y].addXgetTile + x];
  local_24 = 0;
  local_18 = 0x10;
  if (DAT_BuildingsState.buildings[buildingID].buildingType == BT_QUARRY) {
    local_18 = 0x20;
  }
  size = DAT_BuildingsState.buildings[buildingID].widthOrHeight + param_3 * 2;
  iVar8 = DAT_BuildingDefinedData.DAT_BuildingAccessibleTilesCount[size];
  if (0 < iVar8) {
    iVar6 = (int)(short)DAT_BuildingsState.buildings[buildingID].entranceAttemptTileIndex % iVar8;
    DAT_BuildingsState.buildings[buildingID].entranceAttemptTileIndex = (ushort)iVar6;
  }
  psVar1 = &DAT_BuildingsState.buildings[buildingID].buildingEntryX;
  iVar7 = (int)DAT_BuildingsState.buildings[buildingID].terrainHeightUnk;
  *psVar1 = 0;
  psVar2 = &DAT_BuildingsState.buildings[buildingID].buildingEntryY;
  *psVar2 = 0;
  y = 0;
  sVar11 = (short)param_3;
  if (0 < iVar8) {
    puVar3 = &DAT_BuildingsState.buildings[buildingID].y;
    puVar4 = &DAT_BuildingsState.buildings[buildingID].x;
    buildingID = iVar6;
    do {
      setupBuildingEntrancesOffset(size,1,buildingID,0);
      iVar6 = (*(int *)((int)&DAT_ViewportRenderState +
                       (((short)*puVar3 - param_3) + DAT_BuildingsState.DAT_TempYOffset) * 0xc +
                       0x188728) - param_3) + (int)(short)*puVar4 +
              DAT_BuildingsState.DAT_TempXOffset;
      sVar5 = *(short *)((int)&DAT_TileMapState + iVar6 * 2 + 0x2029b0);
      uVar10 = (uint)*(byte *)((int)&DAT_TileMapState + iVar6 + 0x29fa30);
      if (sVar5 != 0) {
        uVar12 = getBuildingHeightForBuildingID((int)sVar5);
        iVar6 = (int)((ulonglong)uVar12 >> 0x20);
        uVar10 = uVar10 + (int)uVar12;
      }
      if ((((((DAT_TileMapState.LogicLayer[iVar6] & 0x50501481U) == 0) &&
            (iVar7 <= (int)(local_18 + uVar10))) && ((int)(uVar10 - local_18) <= iVar7)) &&
          (((fromArea == 0 || ((int)(short)DAT_TileMapState.PathConnectionLayer[iVar6] == fromArea))
           || (iVar6 = Navigation::PathFindingState::calculateCanPlayerUnitsNavigateToAreaFromArea
                                 (&DAT_PathFindingState,playerID,fromArea,
                                  (int)(short)DAT_TileMapState.PathConnectionLayer[iVar6],0),
              iVar6 != 0)))) && (local_24 = local_24 + 1, param_2 <= local_24)) {
        *psVar1 = ((short)DAT_BuildingsState.DAT_TempXOffset - sVar11) + *puVar4;
        *psVar2 = (*puVar3 - sVar11) + (short)DAT_BuildingsState.DAT_TempYOffset;
        return 1;
      }
      buildingID = buildingID + 1;
      if (iVar8 <= buildingID) {
        buildingID = 0;
      }
      y = y + 1;
      iVar6 = buildingID;
    } while (y < iVar8);
  }
  buildingID = iVar6;
  iVar6 = DAT_BuildingDefinedData.DAT_BuildingAccessibleTilesCountForOneLarger[size];
  y = 0;
  if (0 < iVar6) {
    puVar3 = &DAT_BuildingsState.buildings[iVar9].y;
    puVar4 = &DAT_BuildingsState.buildings[iVar9].x;
    do {
      setupNextCandidateLocationComputeOffsets2(&DAT_BuildingsState,size,1,buildingID,0);
      iVar8 = (*(int *)((int)&DAT_ViewportRenderState +
                       (((short)*puVar3 - param_3) + DAT_BuildingsState.DAT_TempYOffset) * 0xc +
                       0x188728) - param_3) + (int)(short)*puVar4 +
              DAT_BuildingsState.DAT_TempXOffset;
      sVar5 = *(short *)((int)&DAT_TileMapState + iVar8 * 2 + 0x2029b0);
      uVar10 = (uint)*(byte *)((int)&DAT_TileMapState + iVar8 + 0x29fa30);
      if (sVar5 != 0) {
        uVar12 = getBuildingHeightForBuildingID((int)sVar5);
        iVar8 = (int)((ulonglong)uVar12 >> 0x20);
        uVar10 = uVar10 + (int)uVar12;
      }
      if (((((DAT_TileMapState.LogicLayer[iVar8] & 0x50501481U) == 0) &&
           (iVar7 <= (int)(uVar10 + 0x10))) &&
          (((int)(uVar10 - 0x10) <= iVar7 &&
           ((((fromArea == 0 ||
              ((int)(short)DAT_TileMapState.PathConnectionLayer[iVar8] == fromArea)) ||
             (iVar8 = Navigation::PathFindingState::calculateCanPlayerUnitsNavigateToAreaFromArea
                                (&DAT_PathFindingState,playerID,fromArea,
                                 (int)(short)DAT_TileMapState.PathConnectionLayer[iVar8],0),
             iVar8 != 0)) ||
            (DAT_BuildingDefinedData.DAT_ABuildingTypeValueArray
             [(short)DAT_BuildingsState.buildings[iVar9].buildingType] != FALSE)))))) &&
         (local_24 = local_24 + 1, param_2 <= local_24)) {
        *psVar1 = ((short)DAT_BuildingsState.DAT_TempXOffset - sVar11) + *puVar4;
        *psVar2 = (*puVar3 - sVar11) + (short)DAT_BuildingsState.DAT_TempYOffset;
        return 1;
      }
      buildingID = buildingID + 1;
      if (iVar6 <= buildingID) {
        buildingID = 0;
      }
      y = y + 1;
    } while (y < iVar6);
  }
  iVar6 = DAT_BuildingDefinedData.DAT_BuildingAccessibleTilesCount[size];
  if (iVar6 < 1) {
    buildingID = 0;
  }
  else {
    buildingID = (int)(short)DAT_BuildingsState.buildings[iVar9].entranceAttemptTileIndex % iVar6;
    DAT_BuildingsState.buildings[iVar9].entranceAttemptTileIndex = (ushort)buildingID;
  }
  y = 0;
  if (0 < iVar6) {
    puVar3 = &DAT_BuildingsState.buildings[iVar9].y;
    puVar4 = &DAT_BuildingsState.buildings[iVar9].x;
    do {
      setupBuildingEntrancesOffset(size,1,buildingID,0);
      iVar9 = (*(int *)((int)&DAT_ViewportRenderState +
                       (((short)*puVar3 - param_3) + DAT_BuildingsState.DAT_TempYOffset) * 0xc +
                       0x188728) - param_3) + (int)(short)*puVar4 +
              DAT_BuildingsState.DAT_TempXOffset;
      sVar5 = *(short *)((int)&DAT_TileMapState + iVar9 * 2 + 0x2029b0);
      uVar10 = (uint)*(byte *)((int)&DAT_TileMapState + iVar9 + 0x29fa30);
      if (sVar5 != 0) {
        uVar12 = getBuildingHeightForBuildingID((int)sVar5);
        iVar9 = (int)((ulonglong)uVar12 >> 0x20);
        uVar10 = uVar10 + (int)uVar12;
      }
      if ((((DAT_TileMapState.LogicLayer[iVar9] & 0x50501481U) == 0) &&
          (iVar7 <= (int)(uVar10 + 0x10))) &&
         (((int)(uVar10 - 0x10) <= iVar7 &&
          ((DAT_TileMapState.PathConnectionLayer[iVar9] != 0 &&
           (local_24 = local_24 + 1, param_2 <= local_24)))))) {
        *psVar1 = ((short)DAT_BuildingsState.DAT_TempXOffset - sVar11) + *puVar4;
        *psVar2 = (*puVar3 - sVar11) + (short)DAT_BuildingsState.DAT_TempYOffset;
        return 2;
      }
      buildingID = buildingID + 1;
      if (iVar6 <= buildingID) {
        buildingID = 0;
      }
      y = y + 1;
    } while (y < iVar6);
  }
  return 0;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::computeBuildingEntranceFlagsForOrientations @ 0041b7c0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Buildings::BuildingsState::computeBuildingEntranceFlagsForOrientations
          (BuildingsState *this,int param_1)

{
  uint uVar1;
  int iVar2;
  uint uVar3;
  int extraout_ECX;
  int iVar4;
  int iVar5;
  int iVar6;
  
  iVar6 = param_1 * 0x32c;
  uVar1 = DAT_BuildingsState.buildings[param_1].widthOrHeight;
  iVar2 = DAT_BuildingDefinedData.DAT_BuildingAccessibleTilesCount[uVar1];
  if (uVar1 == 4) {
    iVar5 = iVar2 + -1;
  }
  else {
    if ((uVar1 != 5) && (uVar1 != 6)) {
      return;
    }
    iVar5 = iVar2 + -2;
  }
  iVar4 = 0;
  *(undefined4 *)&DAT_BuildingsState.buildings[param_1].field_0x280 = 0;
  if (0 < iVar2) {
    do {
      setupBuildingEntrancesOffset(uVar1,1,iVar5,0);
      iVar5 = iVar5 + 1;
      if (iVar2 <= iVar5) {
        iVar5 = 0;
      }
      uVar3 = DAT_TileMapState.LogicLayer
              [DAT_ViewportRenderState.translationMatrix
               [(int)*(short *)(iVar6 + 0x104 + extraout_ECX) + *(int *)(extraout_ECX + 0x18e02c)].
               addXgetTile + (int)*(short *)(iVar6 + 0x102 + extraout_ECX) +
               *(int *)(extraout_ECX + 0x18e028)];
      if ((((uVar3 & 0x100) != 0) && ((uVar3 & 2) == 0)) && ((uVar3 & 0x200) == 0)) {
        *(undefined1 *)(iVar4 / (int)uVar1 + iVar6 + 0x294 + extraout_ECX) = 1;
      }
      iVar4 = iVar4 + 1;
    } while (iVar4 < iVar2);
  }
  return;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::findAccessibleAreaNearBuildingLocation @ 0041bab0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Map::Buildings::BuildingsState::findAccessibleAreaNearBuildingLocation
          (undefined4 this,int x,int y,int buildingSize)

{
  int iVar1;
  int iVar2;
  int extraout_ECX;
  int iVar3;
  
  iVar1 = DAT_BuildingDefinedData.DAT_BuildingAccessibleTilesCount[buildingSize];
  iVar3 = 0;
  if (0 < iVar1) {
    do {
      setupBuildingEntrancesOffset(buildingSize,1,iVar3,0);
      iVar2 = DAT_ViewportRenderState.translationMatrix[*(int *)(extraout_ECX + 0x18e02c) + y].
              addXgetTile + *(int *)(extraout_ECX + 0x18e028) + x;
      if (DAT_TileMapState.PathConnectionLayer[iVar2] != 0) {
        return (int)(short)DAT_TileMapState.PathConnectionLayer[iVar2];
      }
      iVar3 = iVar3 + 1;
    } while (iVar3 < iVar1);
  }
  return 0;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::buildingIsAccessible @ 00421a40 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* returns 2 if a gate is locked. returns 1 if accessible.
   decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Map::Buildings::BuildingsState::buildingIsAccessible
          (BuildingsState *this,int buildingID,int amountUnk)

{
  short sVar1;
  bool bVar2;
  uint uVar3;
  dword fromArea;
  int iVar4;
  int iVar5;
  uint uVar6;
  undefined8 uVar7;
  
  if (buildingID < 1) {
    return 0;
  }
  iVar5 = (int)DAT_BuildingsState.buildings[buildingID].owner;
  fromArea = (dword)(short)DAT_TileMapState.PathConnectionLayer
                           [DAT_GameState.playerDataArray[iVar5].campground.tileEntry];
  uVar3 = (uint)*(byte *)(DAT_ViewportRenderState.translationMatrix
                          [(short)DAT_BuildingsState.buildings[buildingID].y].addXgetTile +
                          0x1d32c38 + (int)(short)DAT_BuildingsState.buildings[buildingID].x);
  sVar1 = DAT_BuildingsState.buildings[buildingID].buildingEntryX;
  if ((sVar1 == 0) && (DAT_BuildingsState.buildings[buildingID].buildingEntryY == 0)) {
    bVar2 = true;
  }
  else {
    iVar4 = (int)sVar1 +
            DAT_ViewportRenderState.translationMatrix
            [DAT_BuildingsState.buildings[buildingID].buildingEntryY].addXgetTile;
    uVar6 = (uint)DAT_TileMapState.HeightLayer[iVar4];
    if (DAT_TileMapState.BuildingLayer[iVar4] != 0) {
      uVar7 = getBuildingHeightForBuildingID((int)(short)DAT_TileMapState.BuildingLayer[iVar4]);
      iVar4 = (int)((ulonglong)uVar7 >> 0x20);
      uVar6 = uVar6 + (int)uVar7;
    }
    bVar2 = (DAT_TileMapState.LogicLayer[iVar4] & 0x50501481U) != 0 ||
            ((int)(uVar3 + 0x10) < (int)uVar6 || (int)(uVar6 + 0x10) < (int)uVar3);
    if ((((fromArea != 0) && ((int)(short)DAT_TileMapState.PathConnectionLayer[iVar4] != fromArea))
        && (DAT_BuildingDefinedData.DAT_ABuildingTypeValueArray
            [(short)DAT_BuildingsState.buildings[buildingID].buildingType] == FALSE)) &&
       (iVar5 = Navigation::PathFindingState::calculateCanPlayerUnitsNavigateToAreaFromArea
                          (&DAT_PathFindingState,iVar5,fromArea,
                           (int)(short)DAT_TileMapState.PathConnectionLayer[iVar4],0), iVar5 == 0))
    {
      bVar2 = true;
    }
  }
  iVar5 = 1;
  DAT_BuildingsState.buildings[buildingID].unknownAccessibilityRelatedFlag = 1;
  if (bVar2) {
    setBuildingInitialEntryTileTry(&DAT_BuildingsState,buildingID,0);
    iVar5 = determineBuildingEntranceFromKeepArea(&DAT_BuildingsState,buildingID,amountUnk,FALSE);
    if (iVar5 == 0) {
      DAT_BuildingsState.buildings[buildingID].unknownAccessibilityRelatedFlag = 0;
      return 0;
    }
    iVar5 = (iVar5 == 2) + 1;
  }
  return iVar5;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::resolveBuildingEntryAccessibility @ 00421be0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

char __thiscall
_HoldStrong::Map::Buildings::BuildingsState::resolveBuildingEntryAccessibility
          (BuildingsState *this,int buildingID,int param_2,int x,int y)

{
  short sVar1;
  bool bVar2;
  int iVar3;
  char cVar4;
  dword fromArea;
  uint uVar5;
  uint uVar6;
  undefined8 uVar7;
  
  if (buildingID < 1) {
    return '\0';
  }
  fromArea = (dword)(short)DAT_TileMapState.PathConnectionLayer
                           [DAT_ViewportRenderState.translationMatrix[y].addXgetTile + x];
  sVar1 = DAT_BuildingsState.buildings[buildingID].buildingEntryX;
  uVar6 = (uint)*(byte *)(DAT_ViewportRenderState.translationMatrix
                          [(short)DAT_BuildingsState.buildings[buildingID].y].addXgetTile +
                          0x1d32c38 + (int)(short)DAT_BuildingsState.buildings[buildingID].x);
  if ((sVar1 == 0) && (DAT_BuildingsState.buildings[buildingID].buildingEntryY == 0)) {
    bVar2 = true;
  }
  else {
    iVar3 = (int)sVar1 +
            DAT_ViewportRenderState.translationMatrix
            [DAT_BuildingsState.buildings[buildingID].buildingEntryY].addXgetTile;
    uVar5 = (uint)DAT_TileMapState.HeightLayer[iVar3];
    if (DAT_TileMapState.BuildingLayer[iVar3] != 0) {
      uVar7 = getBuildingHeightForBuildingID((int)(short)DAT_TileMapState.BuildingLayer[iVar3]);
      iVar3 = (int)((ulonglong)uVar7 >> 0x20);
      uVar5 = uVar5 + (int)uVar7;
    }
    bVar2 = (DAT_TileMapState.LogicLayer[iVar3] & 0x50501481U) != 0 ||
            ((int)(uVar6 + 0x10) < (int)uVar5 || (int)(uVar5 + 0x10) < (int)uVar6);
    if (((fromArea != 0) && ((int)(short)DAT_TileMapState.PathConnectionLayer[iVar3] != fromArea))
       && (iVar3 = Navigation::PathFindingState::calculateCanPlayerUnitsNavigateToAreaFromArea
                             (&DAT_PathFindingState,
                              (int)DAT_BuildingsState.buildings[buildingID].owner,fromArea,
                              (int)(short)DAT_TileMapState.PathConnectionLayer[iVar3],0), iVar3 == 0
          )) {
      bVar2 = true;
    }
  }
  cVar4 = '\x01';
  DAT_BuildingsState.buildings[buildingID].unknownAccessibilityRelatedFlag = 1;
  if (bVar2) {
    setBuildingInitialEntryTileTry(&DAT_BuildingsState,buildingID,0);
    iVar3 = determineBuildingEntranceFromCustomArea(&DAT_BuildingsState,buildingID,param_2,0,x,y);
    if (iVar3 == 0) {
      DAT_BuildingsState.buildings[buildingID].unknownAccessibilityRelatedFlag = 0;
      return '\0';
    }
    cVar4 = (iVar3 == 2) + '\x01';
  }
  return cVar4;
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

