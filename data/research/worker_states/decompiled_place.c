
// ================= _HoldStrong::Map::TileMapState::placeTower @ 00507130 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::placeTower
          (TileMapState *this,int param_1,uint param_2,uint param_3,undefined4 param_4,uint size,
          int param_6,undefined4 param_7)

{
  int buildingID;
  int iVar1;
  TileMapState *this_00;
  int iVar2;
  
  iVar1 = DAT_GameCore.uniqueGameObjectTracker;
  iVar2 = 0;
  buildingID = Buildings::BuildingsState::setupBuildingData
                         (&DAT_BuildingsState,param_1,param_2,param_3,param_7,(int)(short)param_4,
                          size,param_1,param_6);
  DAT_TileMapState.placedBuildingID = buildingID;
  DAT_BuildingsState.buildings[buildingID].uidWhenPlaced = iVar1;
  do {
    getBuildingSizeIndexMappingData(iVar2,size);
    iVar1 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + param_3].
            addXgetTile + param_2 + DAT_TileMapState.buildingX;
    if (iVar2 < 0x24) {
      *(int *)(DAT_BuildingsState.buildings[buildingID].workers + iVar2 * 2 + 8) = iVar1;
    }
    DAT_TileMapState.HeightLayer[iVar1] = (byte)param_7;
    if (DAT_TerrainDefinedData.TowerTileOffsetsBySize[size][0] == iVar2) {
      DAT_TileMapState.LogicLayer[iVar1] = DAT_TileMapState.LogicLayer[iVar1] | 0x400;
    }
    else if (DAT_TerrainDefinedData.TowerTileOffsetsBySize[size][1] == iVar2) {
      DAT_TileMapState.LogicLayer[iVar1] = DAT_TileMapState.LogicLayer[iVar1] | 0x400;
    }
    else if (DAT_TerrainDefinedData.TowerTileOffsetsBySize[size][2] == iVar2) {
      DAT_TileMapState.LogicLayer[iVar1] = DAT_TileMapState.LogicLayer[iVar1] | 0x400;
    }
    else if (DAT_TerrainDefinedData.TowerTileOffsetsBySize[size][3] == iVar2) {
      DAT_TileMapState.LogicLayer[iVar1] = DAT_TileMapState.LogicLayer[iVar1] | 0x400;
    }
    else {
      DAT_TileMapState.LogicLayer[iVar1] = DAT_TileMapState.LogicLayer[iVar1] | 0x10000000;
    }
    DAT_TileMapState.BuildingLayer[iVar1] = (ushort)buildingID;
    iVar2 = iVar2 + 1;
    DAT_TileMapState.BuildingWasLayer[iVar1] = (uchar)param_4;
    DAT_TileMapState.ChangedLayer[iVar1] = 2;
  } while (iVar2 < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(buildingID);
  updatePathLinkagesForBuilding(this_00,buildingID);
  return;
}


// ================= _HoldStrong::Map::TileMapState::placeGatehouseSmall @ 00507420 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::placeGatehouseSmall
          (TileMapState *this,int param_1,uint param_2,uint param_3,undefined4 param_4,uint param_5,
          int param_6,undefined4 param_7)

{
  int buildingID;
  int iVar1;
  TileMapState *this_00;
  int iVar2;
  
  iVar1 = DAT_GameCore.uniqueGameObjectTracker;
  iVar2 = 0;
  buildingID = Buildings::BuildingsState::setupBuildingData
                         (&DAT_BuildingsState,param_1,param_2,param_3,param_7,(int)(short)param_4,
                          param_5,param_1,param_6);
  DAT_TileMapState.placedBuildingID = buildingID;
  DAT_BuildingsState.buildings[buildingID].uidWhenPlaced = iVar1;
  do {
    getBuildingSizeIndexMappingData(iVar2,param_5);
    iVar1 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + param_3].
            addXgetTile + param_2 + DAT_TileMapState.buildingX;
    if (iVar2 < 0x24) {
      *(int *)(DAT_BuildingsState.buildings[buildingID].workers + iVar2 * 2 + 8) = iVar1;
    }
    DAT_TileMapState.HeightLayer[iVar1] = (char)param_7 + 0x5a;
    DAT_TileMapState.LogicLayer[iVar1] = DAT_TileMapState.LogicLayer[iVar1] | 0x100;
    DAT_TileMapState.WallOwnerLayer[iVar1] =
         DAT_TileMapState.WallOwnerLayer[iVar1] & 0xf8 | (char)param_1 - 1U;
    DAT_TileMapState.MiscDisplayLayer[iVar1] = DAT_TileMapState.MiscDisplayLayer[iVar1] | 0x20;
    DAT_TileMapState.BuildingLayer[iVar1] = (ushort)buildingID;
    iVar2 = iVar2 + 1;
    DAT_TileMapState.BuildingWasLayer[iVar1] = (uchar)param_4;
    DAT_TileMapState.ChangedLayer[iVar1] = 2;
  } while (iVar2 < DAT_TileMapState.constructionTileCount);
  if (param_6 == 0x50) {
    iVar1 = 2;
  }
  else {
    iVar1 = 0;
  }
  Navigation::PathFindingState::createClimbData(&DAT_PathFindingState,4,buildingID,0,iVar1);
  setMiscDisplayLayer(buildingID);
  updatePathLinkagesForBuilding(this_00,buildingID);
  return;
}


// ================= _HoldStrong::Map::TileMapState::placeGatehouseLarge @ 00507560 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::placeGatehouseLarge
          (TileMapState *this,int param_1,uint param_2,uint param_3,undefined4 param_4,uint param_5,
          int param_6,undefined4 param_7)

{
  int buildingID;
  int iVar1;
  TileMapState *this_00;
  int iVar2;
  
  iVar1 = DAT_GameCore.uniqueGameObjectTracker;
  iVar2 = 0;
  buildingID = Buildings::BuildingsState::setupBuildingData
                         (&DAT_BuildingsState,param_1,param_2,param_3,param_7,(int)(short)param_4,
                          param_5,param_1,param_6);
  DAT_TileMapState.placedBuildingID = buildingID;
  DAT_BuildingsState.buildings[buildingID].uidWhenPlaced = iVar1;
  do {
    getBuildingSizeIndexMappingData(iVar2,param_5);
    iVar1 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + param_3].
            addXgetTile + param_2 + DAT_TileMapState.buildingX;
    if (iVar2 < 0x24) {
      *(int *)(DAT_BuildingsState.buildings[buildingID].workers + iVar2 * 2 + 8) = iVar1;
    }
    DAT_TileMapState.HeightLayer[iVar1] = (char)param_7 + 0x5a;
    DAT_TileMapState.LogicLayer[iVar1] = DAT_TileMapState.LogicLayer[iVar1] | 0x100;
    DAT_TileMapState.WallOwnerLayer[iVar1] =
         DAT_TileMapState.WallOwnerLayer[iVar1] & 0xf8 | (char)param_1 - 1U;
    DAT_TileMapState.MiscDisplayLayer[iVar1] = DAT_TileMapState.MiscDisplayLayer[iVar1] | 0x20;
    DAT_TileMapState.BuildingLayer[iVar1] = (ushort)buildingID;
    iVar2 = iVar2 + 1;
    DAT_TileMapState.BuildingWasLayer[iVar1] = (uchar)param_4;
    DAT_TileMapState.ChangedLayer[iVar1] = 2;
  } while (iVar2 < DAT_TileMapState.constructionTileCount);
  if (param_6 == 0x50) {
    iVar1 = 2;
  }
  else {
    iVar1 = 0;
  }
  Navigation::PathFindingState::createClimbData(&DAT_PathFindingState,3,buildingID,0,iVar1);
  setMiscDisplayLayer(buildingID);
  updatePathLinkagesForBuilding(this_00,buildingID);
  return;
}


// ================= _HoldStrong::Map::TileMapState::placeBarracks @ 005076a0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::placeBarracks
          (TileMapState *this,int playerID,uint xPosition,int *yPosition_param,
          undefined4 buildingType,uint buildingSize,int buildingOrientation,undefined4 param_7)

{
  int *piVar1;
  int iVar2;
  int iVar3;
  int iVar4;
  TileMapState *this_00;
  TileMapState *this_01;
  TileMapState *this_02;
  TileMapState *this_03;
  TileMapState *this_04;
  uint uVar5;
  int iVar6;
  uint uVar7;
  int iVar8;
  int local_c;
  
  piVar1 = yPosition_param;
  iVar8 = DAT_GameCore.uniqueGameObjectTracker;
  iVar6 = 0;
  if (buildingOrientation == 0xf) {
    local_c = 0;
  }
  else {
    local_c = buildingOrientation / 2;
  }
  iVar2 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,playerID,xPosition,(uint)yPosition_param,param_7,
                     (int)(short)buildingType,buildingSize,playerID,0xf);
  iVar3 = (int)(short)(ushort)iVar2;
  DAT_TileMapState.placedBuildingID = iVar3;
  DAT_BuildingsState.buildings[iVar3].uidWhenPlaced = iVar8;
  yPosition_param = &DAT_BuildingsState.buildings[iVar3].tileRef1;
  do {
    getBuildingSizeIndexMappingData(iVar6,buildingSize);
    iVar4 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + (int)piVar1].
            addXgetTile + DAT_TileMapState.buildingX + xPosition;
    *yPosition_param = iVar4;
    DAT_TileMapState.HeightLayer[iVar4] = (byte)param_7;
    DAT_TileMapState.LogicLayer[iVar4] = DAT_TileMapState.LogicLayer[iVar4] | 0x400;
    DAT_TileMapState.BuildingLayer[iVar4] = (ushort)iVar2;
    iVar6 = iVar6 + 1;
    yPosition_param = yPosition_param + 1;
    DAT_TileMapState.BuildingWasLayer[iVar4] = (uchar)buildingType;
    DAT_TileMapState.ChangedLayer[iVar4] = 2;
  } while (iVar6 < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(iVar3);
  updatePathLinkagesForBuilding(this_00,iVar3);
  uVar7 = (int)piVar1 + DAT_TerrainDefinedData.BuildingPartsOffsets[local_c][0].y;
  uVar5 = xPosition + DAT_TerrainDefinedData.BuildingPartsOffsets[local_c][0].x;
  iVar6 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,playerID,uVar5,uVar7,param_7,BT_PARADEGROUND3,5,playerID,
                     0xf);
  iVar2 = (int)(short)(ushort)iVar6;
  DAT_BuildingsState.buildings[iVar2].uidWhenPlaced = iVar8;
  DAT_BuildingsState.buildings[iVar2].quarryStockpileID =
       (undefined2)DAT_TileMapState.placedBuildingID;
  buildingSize = 0;
  do {
    getBuildingSizeIndexMappingData(buildingSize,DAT_BuildingsState.buildings[iVar2].widthOrHeight);
    iVar3 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + uVar7].
            addXgetTile + DAT_TileMapState.buildingX + uVar5;
    resetTileAndClearMoat(&DAT_TileMapState,iVar3);
    DAT_TileMapState.HeightLayer[iVar3] = (byte)param_7;
    if ((DAT_TileMapState.buildingX == 2) && (DAT_TileMapState.buildingY == 2)) {
      DAT_TileMapState.LogicLayer[iVar3] = DAT_TileMapState.LogicLayer[iVar3] | 0x400;
    }
    DAT_TileMapState.BuildingLayer[iVar3] = (ushort)iVar6;
    buildingSize = buildingSize + 1;
    DAT_TileMapState.BuildingWasLayer[iVar3] = (uchar)buildingType;
    DAT_TileMapState.ChangedLayer[iVar3] = 2;
  } while ((int)buildingSize < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(iVar2);
  updatePathLinkagesForBuilding(this_01,iVar2);
  Navigation::PathFindingState::updateWalkAndPathLayer(&DAT_PathFindingState,8,uVar5,uVar7);
  uVar7 = DAT_TerrainDefinedData.BuildingPartsOffsets[local_c][1].y + (int)piVar1;
  uVar5 = DAT_TerrainDefinedData.BuildingPartsOffsets[local_c][1].x + xPosition;
  iVar6 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,playerID,uVar5,uVar7,param_7,BT_PARADEGROUND4,5,playerID,
                     0xf);
  iVar2 = (int)(short)(ushort)iVar6;
  DAT_BuildingsState.buildings[iVar2].uidWhenPlaced = iVar8;
  DAT_BuildingsState.buildings[iVar2].quarryStockpileID =
       (undefined2)DAT_TileMapState.placedBuildingID;
  buildingSize = 0;
  do {
    getBuildingSizeIndexMappingData(buildingSize,DAT_BuildingsState.buildings[iVar2].widthOrHeight);
    iVar3 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + uVar7].
            addXgetTile + DAT_TileMapState.buildingX + uVar5;
    resetTileAndClearMoat(&DAT_TileMapState,iVar3);
    DAT_TileMapState.HeightLayer[iVar3] = (byte)param_7;
    if ((DAT_TileMapState.buildingX == 2) && (DAT_TileMapState.buildingY == 2)) {
      DAT_TileMapState.LogicLayer[iVar3] = DAT_TileMapState.LogicLayer[iVar3] | 0x400;
    }
    DAT_TileMapState.BuildingLayer[iVar3] = (ushort)iVar6;
    buildingSize = buildingSize + 1;
    DAT_TileMapState.BuildingWasLayer[iVar3] = (uchar)buildingType;
    DAT_TileMapState.ChangedLayer[iVar3] = 2;
  } while ((int)buildingSize < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(iVar2);
  updatePathLinkagesForBuilding(this_02,iVar2);
  Navigation::PathFindingState::updateWalkAndPathLayer(&DAT_PathFindingState,8,uVar5,uVar7);
  uVar7 = DAT_TerrainDefinedData.BuildingPartsOffsets[local_c][2].y + (int)piVar1;
  uVar5 = DAT_TerrainDefinedData.BuildingPartsOffsets[local_c][2].x + xPosition;
  iVar6 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,playerID,uVar5,uVar7,param_7,BT_PARADEGROUND2,5,playerID,
                     0xf);
  iVar2 = (int)(short)(ushort)iVar6;
  DAT_BuildingsState.buildings[iVar2].uidWhenPlaced = iVar8;
  DAT_BuildingsState.buildings[iVar2].quarryStockpileID =
       (undefined2)DAT_TileMapState.placedBuildingID;
  buildingSize = 0;
  do {
    getBuildingSizeIndexMappingData(buildingSize,DAT_BuildingsState.buildings[iVar2].widthOrHeight);
    iVar8 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + uVar7].
            addXgetTile + DAT_TileMapState.buildingX + uVar5;
    resetTileAndClearMoat(this_03,iVar8);
    DAT_TileMapState.HeightLayer[iVar8] = (byte)param_7;
    if ((DAT_TileMapState.buildingX == 2) && (DAT_TileMapState.buildingY == 2)) {
      DAT_TileMapState.LogicLayer[iVar8] = DAT_TileMapState.LogicLayer[iVar8] | 0x400;
    }
    DAT_TileMapState.BuildingLayer[iVar8] = (ushort)iVar6;
    DAT_TileMapState.BuildingWasLayer[iVar8] = (uchar)buildingType;
    buildingSize = buildingSize + 1;
    DAT_TileMapState.ChangedLayer[iVar8] = 2;
  } while ((int)buildingSize < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(iVar2);
  updatePathLinkagesForBuilding(this_04,iVar2);
  Navigation::PathFindingState::updateWalkAndPathLayer(&DAT_PathFindingState,8,uVar5,uVar7);
  if ((short)buildingType == 8) {
    Buildings::BuildingsState::setupMercenaryPostCampgroundPositions(&DAT_BuildingsState,playerID);
  }
  else {
    Buildings::BuildingsState::setupBarracksCampgroundPositions(&DAT_BuildingsState,playerID);
  }
  if (((playerID == DAT_GameSynchronyState.currentPlayerSlotID) &&
      (DAT_GameState.playerDataArray[playerID].availablePeasantsAtFire <
       (int)DAT_BuildingsState.buildings[iVar2].buildingTypeBasedEmployeeCount)) &&
     ((DAT_GameState.playerDataArray[playerID].populationCap <=
       DAT_GameState.playerDataArray[playerID].currentPopulation ||
      (DAT_GameState.playerDataArray[playerID].popularity < 5000)))) {
    UI::BottomLeftTextDisplayState::setBottomLeftTextDisplayText
              (&DAT_BottomLeftTextDisplayState,1,0x4d,1,(TextMessageBLLookupStructUnion)0x0,100,6000
              );
  }
  return;
}


// ================= _HoldStrong::Map::TileMapState::placeEngineersguild @ 00507bd0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::placeEngineersguild
          (TileMapState *this,int param_1,int *param_2,uint param_3,undefined4 param_4,uint param_5,
          int param_6,undefined4 param_7)

{
  int *piVar1;
  int iVar2;
  int buildingID;
  int iVar3;
  TileMapState *this_00;
  TileMapState *this_01;
  uint y;
  uint x;
  int iVar4;
  int iVar5;
  int local_8;
  
  piVar1 = param_2;
  iVar5 = DAT_GameCore.uniqueGameObjectTracker;
  iVar4 = 0;
  if (param_6 == 0xf) {
    local_8 = 0;
  }
  else {
    local_8 = param_6 / 2;
  }
  iVar2 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,param_1,(uint)param_2,param_3,param_7,(int)(short)param_4,
                     param_5,param_1,0xf);
  buildingID = (int)(short)(ushort)iVar2;
  DAT_TileMapState.placedBuildingID = buildingID;
  DAT_BuildingsState.buildings[buildingID].uidWhenPlaced = iVar5;
  param_2 = &DAT_BuildingsState.buildings[buildingID].tileRef1;
  do {
    getBuildingSizeIndexMappingData(iVar4,param_5);
    iVar3 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + param_3].
            addXgetTile + DAT_TileMapState.buildingX + (int)piVar1;
    *param_2 = iVar3;
    DAT_TileMapState.HeightLayer[iVar3] = (byte)param_7;
    DAT_TileMapState.LogicLayer[iVar3] = DAT_TileMapState.LogicLayer[iVar3] | 0x400;
    DAT_TileMapState.BuildingLayer[iVar3] = (ushort)iVar2;
    iVar4 = iVar4 + 1;
    param_2 = param_2 + 1;
    DAT_TileMapState.BuildingWasLayer[iVar3] = (uchar)param_4;
    DAT_TileMapState.ChangedLayer[iVar3] = 2;
  } while (iVar4 < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(buildingID);
  updatePathLinkagesForBuilding(this_00,buildingID);
  x = (int)piVar1 + DAT_TerrainDefinedData.BuildingPartsOffsets[local_8][1].x;
  y = param_3 + DAT_TerrainDefinedData.BuildingPartsOffsets[local_8][1].y;
  iVar4 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,param_1,x,y,param_7,BT_PARADEGROUND,5,param_1,0xf);
  iVar2 = (int)(short)(ushort)iVar4;
  DAT_BuildingsState.buildings[iVar2].uidWhenPlaced = iVar5;
  DAT_BuildingsState.buildings[iVar2].quarryStockpileID =
       (undefined2)DAT_TileMapState.placedBuildingID;
  param_5 = 0;
  do {
    getBuildingSizeIndexMappingData(param_5,DAT_BuildingsState.buildings[iVar2].widthOrHeight);
    iVar5 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + y].addXgetTile +
            DAT_TileMapState.buildingX + x;
    resetTileAndClearMoat(&DAT_TileMapState,iVar5);
    DAT_TileMapState.HeightLayer[iVar5] = (byte)param_7;
    DAT_TileMapState.BuildingLayer[iVar5] = (ushort)iVar4;
    param_5 = param_5 + 1;
    DAT_TileMapState.BuildingWasLayer[iVar5] = (uchar)param_4;
    DAT_TileMapState.ChangedLayer[iVar5] = 2;
  } while ((int)param_5 < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(iVar2);
  updatePathLinkagesForBuilding(this_01,iVar2);
  Navigation::PathFindingState::updateWalkAndPathLayer(&DAT_PathFindingState,8,x,y);
  Buildings::BuildingsState::setupEngineersGuildParagroundPositions(&DAT_BuildingsState,param_1);
  return;
}


// ================= _HoldStrong::Map::TileMapState::placeTunnelersguild @ 00507e00 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::placeTunnelersguild
          (TileMapState *this,int param_1,int *param_2,uint param_3,undefined4 param_4,uint param_5,
          int param_6,undefined4 param_7)

{
  int *piVar1;
  int iVar2;
  int buildingID;
  int iVar3;
  TileMapState *this_00;
  TileMapState *this_01;
  uint y;
  uint x;
  int iVar4;
  int iVar5;
  int local_8;
  
  piVar1 = param_2;
  iVar5 = DAT_GameCore.uniqueGameObjectTracker;
  iVar4 = 0;
  if (param_6 == 0xf) {
    local_8 = 0;
  }
  else {
    local_8 = param_6 / 2;
  }
  iVar2 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,param_1,(uint)param_2,param_3,param_7,(int)(short)param_4,
                     param_5,param_1,0xf);
  buildingID = (int)(short)(ushort)iVar2;
  DAT_TileMapState.placedBuildingID = buildingID;
  DAT_BuildingsState.buildings[buildingID].uidWhenPlaced = iVar5;
  param_2 = &DAT_BuildingsState.buildings[buildingID].tileRef1;
  do {
    getBuildingSizeIndexMappingData(iVar4,param_5);
    iVar3 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + param_3].
            addXgetTile + DAT_TileMapState.buildingX + (int)piVar1;
    *param_2 = iVar3;
    DAT_TileMapState.HeightLayer[iVar3] = (byte)param_7;
    DAT_TileMapState.LogicLayer[iVar3] = DAT_TileMapState.LogicLayer[iVar3] | 0x400;
    DAT_TileMapState.BuildingLayer[iVar3] = (ushort)iVar2;
    iVar4 = iVar4 + 1;
    param_2 = param_2 + 1;
    DAT_TileMapState.BuildingWasLayer[iVar3] = (uchar)param_4;
    DAT_TileMapState.ChangedLayer[iVar3] = 2;
  } while (iVar4 < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(buildingID);
  updatePathLinkagesForBuilding(this_00,buildingID);
  x = (int)piVar1 + DAT_TerrainDefinedData.BuildingPartsOffsets[local_8][1].x;
  y = param_3 + DAT_TerrainDefinedData.BuildingPartsOffsets[local_8][1].y;
  iVar4 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,param_1,x,y,param_7,BT_PARADEGROUND5,5,param_1,0xf);
  iVar2 = (int)(short)(ushort)iVar4;
  DAT_BuildingsState.buildings[iVar2].uidWhenPlaced = iVar5;
  DAT_BuildingsState.buildings[iVar2].quarryStockpileID =
       (undefined2)DAT_TileMapState.placedBuildingID;
  param_5 = 0;
  do {
    getBuildingSizeIndexMappingData(param_5,DAT_BuildingsState.buildings[iVar2].widthOrHeight);
    iVar5 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + y].addXgetTile +
            DAT_TileMapState.buildingX + x;
    resetTileAndClearMoat(&DAT_TileMapState,iVar5);
    DAT_TileMapState.HeightLayer[iVar5] = (byte)param_7;
    DAT_TileMapState.BuildingLayer[iVar5] = (ushort)iVar4;
    param_5 = param_5 + 1;
    DAT_TileMapState.BuildingWasLayer[iVar5] = (uchar)param_4;
    DAT_TileMapState.ChangedLayer[iVar5] = 2;
  } while ((int)param_5 < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(iVar2);
  updatePathLinkagesForBuilding(this_01,iVar2);
  Navigation::PathFindingState::updateWalkAndPathLayer(&DAT_PathFindingState,8,x,y);
  Buildings::BuildingsState::setupTunnelersGuildCampgroundPositions(&DAT_BuildingsState,param_1);
  return;
}


// ================= _HoldStrong::Map::TileMapState::placeOilsmelter @ 00508030 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::placeOilsmelter
          (TileMapState *this,int param_1,uint param_2,uint param_3,undefined4 param_4,uint param_5,
          int param_6,undefined4 param_7)

{
  ushort uVar1;
  int iVar2;
  int buildingID;
  int iVar3;
  TileMapState *this_00;
  TileMapState *this_01;
  TileMapState *this_02;
  uint y;
  uint x;
  int iVar4;
  int iVar5;
  int local_8;
  
  iVar5 = DAT_GameCore.uniqueGameObjectTracker;
  iVar4 = 0;
  if (param_6 == 0xf) {
    local_8 = 0;
  }
  else {
    local_8 = param_6 / 2;
  }
  iVar2 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,param_1,param_2,param_3,param_7,(int)(short)param_4,param_5
                     ,param_1,0xf);
  buildingID = (int)(short)(ushort)iVar2;
  DAT_TileMapState.placedBuildingID = buildingID;
  DAT_BuildingsState.buildings[buildingID].uidWhenPlaced = iVar5;
  do {
    getBuildingSizeIndexMappingData(iVar4,param_5);
    iVar3 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + param_3].
            addXgetTile + DAT_TileMapState.buildingX + param_2;
    DAT_TileMapState.HeightLayer[iVar3] = (byte)param_7;
    DAT_TileMapState.LogicLayer[iVar3] = DAT_TileMapState.LogicLayer[iVar3] | 0x400;
    DAT_TileMapState.BuildingLayer[iVar3] = (ushort)iVar2;
    iVar4 = iVar4 + 1;
    DAT_TileMapState.BuildingWasLayer[iVar3] = (uchar)param_4;
    DAT_TileMapState.ChangedLayer[iVar3] = 2;
  } while (iVar4 < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(buildingID);
  updatePathLinkagesForBuilding(this_00,buildingID);
  x = param_2 + DAT_TerrainDefinedData.field63_0x19c[local_8].x;
  y = param_3 + DAT_TerrainDefinedData.field63_0x19c[local_8].y;
  iVar4 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,param_1,x,y,param_7,BT_CAMPFIRE,4,param_1,0xf);
  uVar1 = (ushort)iVar4;
  iVar4 = (int)(short)uVar1;
  DAT_BuildingsState.buildings[iVar4].uidWhenPlaced = iVar5;
  DAT_BuildingsState.buildings[iVar4].quarryStockpileID =
       (undefined2)DAT_TileMapState.placedBuildingID;
  DAT_BuildingsState.buildings[buildingID].quarryStockpileID = uVar1;
  param_5 = 0;
  do {
    getBuildingSizeIndexMappingData(param_5,DAT_BuildingsState.buildings[iVar4].widthOrHeight);
    iVar5 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + y].addXgetTile +
            DAT_TileMapState.buildingX + x;
    resetTileAndClearMoat(this_01,iVar5);
    DAT_TileMapState.HeightLayer[iVar5] = (byte)param_7;
    DAT_TileMapState.BuildingLayer[iVar5] = uVar1;
    param_5 = param_5 + 1;
    DAT_TileMapState.BuildingWasLayer[iVar5] = (uchar)param_4;
    DAT_TileMapState.ChangedLayer[iVar5] = 2;
  } while ((int)param_5 < DAT_TileMapState.constructionTileCount);
  Buildings::BuildingsState::setTileRefsForOilSmelter(&DAT_BuildingsState,iVar4);
  setMiscDisplayLayer(iVar4);
  updatePathLinkagesForBuilding(this_02,iVar4);
  Navigation::PathFindingState::updateWalkAndPathLayer(&DAT_PathFindingState,8,x,y);
  return;
}


// ================= _HoldStrong::Map::TileMapState::placeKeep @ 005146d0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::placeKeep
          (TileMapState *this,int playerID,uint x,uint y,BuildingType type,uint size,int orientation
          ,int xyValue)

{
  byte bVar1;
  uint uVar2;
  uint y_00;
  short sVar3;
  uint uVar4;
  int iVar5;
  int iVar6;
  int iVar7;
  TileMapState *this_00;
  TileMapState *this_01;
  TileMapState *this_02;
  int iVar8;
  int iVar9;
  uint x_00;
  uint uVar10;
  uint brushType;
  Logic2 LVar11;
  uint local_18;
  
  y_00 = y;
  uVar2 = x;
  if (DAT_TileMapState.field195_0x554a24 != 0) {
    demolishBuildingsInKeepsConstructionFootprint(&DAT_TileMapState,playerID,x,y,type,size);
    DAT_TileMapState.field195_0x554a24 = 0;
  }
  iVar7 = DAT_GameCore.uniqueGameObjectTracker;
  local_18 = 0;
  y = 0;
  bVar1 = DAT_TileMapState.Logic2Layer
          [DAT_ViewportRenderState.translationMatrix[y_00].addXgetTile + x];
  uVar4 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,playerID,x,y_00,xyValue,(int)(short)(undefined2)type,size,
                     playerID,0xf);
  DAT_TileMapState.placedBuildingID = uVar4;
  DAT_BuildingsState.buildings[uVar4].uidWhenPlaced = iVar7;
  sVar3 = (short)orientation;
  DAT_BuildingsState.buildings[uVar4].orientation = (short)orientation;
  Game::GameStateStructures::computeBuildingCategoryEntryPointAndDestroyEarlierBuilding
            (&DAT_GameState,uVar4,playerID,PDBCE_KEEP);
  if (orientation == 0xf) {
    orientation = 0;
  }
  do {
    getBuildingSizeIndexMappingData(y,size);
    iVar5 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + y_00].addXgetTile
            + DAT_TileMapState.buildingX + uVar2;
    if ((int)y < 0x24) {
      *(int *)(DAT_BuildingsState.buildings[uVar4].workers + y * 2 + 8) = iVar5;
    }
    DAT_TileMapState.HeightLayer[iVar5] = (byte)xyValue;
    if ((undefined2)type == BT_MANORHOUSE) {
      DAT_TileMapState.LogicLayer[iVar5] = DAT_TileMapState.LogicLayer[iVar5] | 0x400;
    }
    else {
      DAT_TileMapState.LogicLayer[iVar5] = DAT_TileMapState.LogicLayer[iVar5] | 0x10000000;
    }
    x._0_2_ = (ushort)uVar4;
    DAT_TileMapState.BuildingLayer[iVar5] = (ushort)x;
    DAT_TileMapState.BuildingWasLayer[iVar5] = (uchar)type;
    if ((bVar1 & 0x90) == 0) {
      LVar11 = L2_EARTH_AND_STONES;
      uVar10 = 6;
    }
    else {
      LVar11 = L2_THICK_SCRUB;
      uVar10 = 3;
    }
    setTerrain(&DAT_TileMapState,playerID,iVar5,DAT_TileMapState.buildingY + y_00,uVar10,L_NONE,
               LVar11);
    DAT_TileMapState.ChangedLayer[iVar5] = 2;
    y = y + 1;
  } while ((int)y < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(uVar4);
  updatePathLinkagesForBuilding(this_00,uVar4);
  if (((undefined2)type == BT_MANORHOUSE) || ((undefined2)type == BT_STONEKEEP)) {
    local_18 = 2;
  }
  iVar5 = orientation / 2 + -0xa0 + (short)(undefined2)type * 4;
  iVar9 = iVar5 * 0x18;
  uVar4 = *(int *)((int)&DAT_TerrainDefinedData + iVar5 * 0x18 + 0x268) + y_00;
  iVar6 = *(int *)((int)&DAT_TerrainDefinedData + iVar9 + 0x264);
  iVar8 = DAT_ViewportRenderState.translationMatrix[uVar4].addXgetTile + iVar6 + uVar2;
  iVar6 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,playerID,iVar6 + uVar2,uVar4,xyValue,BT_KEEPDOOR_LEFT,1,
                     playerID,0xf);
  DAT_BuildingsState.buildings[iVar6].uidWhenPlaced = iVar7;
  DAT_BuildingsState.buildings[iVar6].unknownManorHouseOrStoneKeepRelated = local_18;
  DAT_BuildingsState.buildings[iVar6].quarryStockpileID =
       (undefined2)DAT_TileMapState.placedBuildingID;
  DAT_BuildingsState.buildings[iVar6].orientation = sVar3;
  DAT_TileMapState.LogicLayer[iVar8] = DAT_TileMapState.LogicLayer[iVar8] | 0x400;
  DAT_TileMapState.BuildingLayer[iVar8] = (ushort)iVar6;
  DAT_TileMapState.ChangedLayer[iVar8] = 2;
  Navigation::PathFindingState::updatePathLinkagesInAllEightDirections
            (&DAT_PathFindingState,(int)(short)DAT_BuildingsState.buildings[iVar6].y,iVar8);
  iVar6 = *(int *)((int)&DAT_TerrainDefinedData + iVar9 + 0x26c);
  uVar4 = *(int *)((int)&DAT_TerrainDefinedData + iVar9 + 0x270) + y_00;
  iVar8 = DAT_ViewportRenderState.translationMatrix[uVar4].addXgetTile + iVar6 + uVar2;
  iVar6 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,playerID,iVar6 + uVar2,uVar4,xyValue,BT_KEEPDOOR,1,playerID
                     ,0xf);
  DAT_BuildingsState.buildings[iVar6].uidWhenPlaced = iVar7;
  DAT_BuildingsState.buildings[iVar6].unknownManorHouseOrStoneKeepRelated = local_18 / 2;
  DAT_BuildingsState.buildings[iVar6].quarryStockpileID =
       (undefined2)DAT_TileMapState.placedBuildingID;
  x._0_2_ = (ushort)iVar6;
  DAT_BuildingsState.buildings[iVar6].orientation = sVar3;
  DAT_TileMapState.MiscDisplayLayer[iVar8] = DAT_TileMapState.MiscDisplayLayer[iVar8] | 4;
  DAT_TileMapState.BuildingLayer[iVar8] = (ushort)x;
  DAT_TileMapState.ChangedLayer[iVar8] = 2;
  Navigation::PathFindingState::updatePathLinkagesInAllEightDirections
            (&DAT_PathFindingState,(int)(short)DAT_BuildingsState.buildings[iVar6].y,iVar8);
  iVar6 = *(int *)((int)&DAT_TerrainDefinedData + iVar9 + 0x274);
  uVar4 = *(int *)((int)&DAT_TerrainDefinedData + iVar9 + 0x278) + y_00;
  iVar9 = DAT_ViewportRenderState.translationMatrix[uVar4].addXgetTile + iVar6 + uVar2;
  iVar6 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,playerID,iVar6 + uVar2,uVar4,xyValue,BT_KEEPDOOR_RIGHT,1,
                     playerID,0xf);
  DAT_BuildingsState.buildings[iVar6].uidWhenPlaced = iVar7;
  DAT_BuildingsState.buildings[iVar6].unknownManorHouseOrStoneKeepRelated = local_18;
  DAT_BuildingsState.buildings[iVar6].quarryStockpileID =
       (undefined2)DAT_TileMapState.placedBuildingID;
  DAT_BuildingsState.buildings[iVar6].orientation = sVar3;
  DAT_TileMapState.LogicLayer[iVar9] = DAT_TileMapState.LogicLayer[iVar9] | 0x400;
  DAT_TileMapState.BuildingLayer[iVar9] = (ushort)iVar6;
  DAT_TileMapState.ChangedLayer[iVar9] = 2;
  Navigation::PathFindingState::updatePathLinkagesInAllEightDirections
            (&DAT_PathFindingState,(int)(short)DAT_BuildingsState.buildings[iVar6].y,iVar9);
  uVar10 = y_00 + *(int *)((int)&DAT_TerrainDefinedData + iVar5 * 8 + 0x388);
  x_00 = uVar2 + *(int *)((int)&DAT_TerrainDefinedData + iVar5 * 8 + 900);
  uVar4 = Buildings::BuildingsState::setupBuildingData
                    (&DAT_BuildingsState,playerID,x_00,uVar10,xyValue,BT_CAMPGROUND,7,playerID,0xf);
  DAT_BuildingsState.buildings[uVar4].uidWhenPlaced = iVar7;
  DAT_BuildingsState.buildings[uVar4].quarryStockpileID =
       (undefined2)DAT_TileMapState.placedBuildingID;
  DAT_BuildingsState.buildings[uVar4].orientation = sVar3;
  Game::GameStateStructures::computeBuildingCategoryEntryPointAndDestroyEarlierBuilding
            (&DAT_GameState,uVar4,playerID,PDBCE_CAMPGROUND);
  y = 0;
  do {
    getBuildingSizeIndexMappingData(y,7);
    resetTileAndClearMoat
              (&DAT_TileMapState,
               DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + uVar10].
               addXgetTile + DAT_TileMapState.buildingX + x_00);
    y = y + 1;
  } while ((int)y < DAT_TileMapState.constructionTileCount);
  y = 0;
  do {
    getBuildingSizeIndexMappingData(y,DAT_BuildingsState.buildings[uVar4].widthOrHeight);
    iVar7 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + uVar10].
            addXgetTile + DAT_TileMapState.buildingX + x_00;
    if ((int)y < 0x18) {
      *(int *)(DAT_BuildingsState.buildings[uVar4].workers + y * 2 + 8) =
           DAT_ViewportRenderState.translationMatrix
           [(int)(short)DAT_BuildingsState.buildings[uVar4].y +
            DAT_TerrainDefinedData.field197_0x444[y].y].addXgetTile +
           (int)(short)DAT_BuildingsState.buildings[uVar4].x +
           DAT_TerrainDefinedData.field197_0x444[y].x;
    }
    DAT_TileMapState.HeightLayer[iVar7] = (byte)xyValue;
    if (DAT_TileMapState.buildingX == 3) {
      if (DAT_TileMapState.buildingY == 3) {
        DAT_TileMapState.LogicLayer[iVar7] = DAT_TileMapState.LogicLayer[iVar7] | 0x400;
      }
      if (DAT_TileMapState.buildingX == 3) {
        if (DAT_TileMapState.buildingY == 2) {
          DAT_TileMapState.LogicLayer[iVar7] = DAT_TileMapState.LogicLayer[iVar7] | 0x400;
        }
        if ((DAT_TileMapState.buildingX == 3) && (DAT_TileMapState.buildingY == 4)) {
          DAT_TileMapState.LogicLayer[iVar7] = DAT_TileMapState.LogicLayer[iVar7] | 0x400;
        }
      }
    }
    if ((DAT_TileMapState.buildingX == 2) && (DAT_TileMapState.buildingY == 3)) {
      DAT_TileMapState.LogicLayer[iVar7] = DAT_TileMapState.LogicLayer[iVar7] | 0x400;
    }
    if ((DAT_TileMapState.buildingX == 4) && (DAT_TileMapState.buildingY == 3)) {
      DAT_TileMapState.LogicLayer[iVar7] = DAT_TileMapState.LogicLayer[iVar7] | 0x400;
    }
    x._0_2_ = (ushort)uVar4;
    DAT_TileMapState.BuildingLayer[iVar7] = (ushort)x;
    DAT_TileMapState.ChangedLayer[iVar7] = 2;
    if ((bVar1 & 0x90) == 0) {
      LVar11 = L2_EARTH_AND_STONES;
      brushType = 6;
    }
    else {
      LVar11 = L2_THICK_SCRUB;
      brushType = 3;
    }
    setTerrain(&DAT_TileMapState,playerID,iVar7,DAT_TileMapState.buildingY + uVar10,brushType,L_NONE
               ,LVar11);
    y = y + 1;
  } while ((int)y < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(uVar4);
  updatePathLinkagesForBuilding(this_01,uVar4);
  Navigation::PathFindingState::updateWalkAndPathLayer(&DAT_PathFindingState,10,x_00,uVar10);
  iVar6 = *(int *)((int)&DAT_TerrainDefinedData + iVar5 * 8 + 0x3e4) + uVar2;
  iVar7 = *(int *)((int)&DAT_TerrainDefinedData + iVar5 * 8 + 1000) + y_00;
  y = 0;
  do {
    getBuildingSizeIndexMappingData(y,5);
    resetTileAndClearMoat
              (this_02,DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + iVar7]
                       .addXgetTile + DAT_TileMapState.buildingX + iVar6);
    y = y + 1;
  } while ((int)y < DAT_TileMapState.constructionTileCount);
  placeStockpile(&DAT_TileMapState,playerID,iVar6,iVar7,10,5,0xf,xyValue);
  return;
}


// ================= _HoldStrong::Map::TileMapState::placeDrawbridge @ 00514de0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::placeDrawbridge
          (TileMapState *this,int playerID,uint x,uint y,undefined4 buildingType,uint width,
          int *orientation,undefined4 averageHeight)

{
  int buildingID;
  TileMapState *this_00;
  int iVar1;
  int *piVar2;
  int tile;
  
  iVar1 = 0;
  buildingID = Buildings::BuildingsState::setupBuildingData
                         (&DAT_BuildingsState,playerID,x,y,averageHeight,(int)(short)buildingType,
                          width,playerID,(int)orientation);
  orientation = DAT_TerrainDefinedData.DrawbridgeOrientationMapping[(int)orientation / 2];
  piVar2 = &DAT_BuildingsState.buildings[buildingID].tileRef1;
  DAT_TileMapState.placedBuildingID = buildingID;
  do {
    getBuildingSizeIndexMappingData(iVar1,width);
                    /* fixme: repurposed parameter */
    averageHeight._0_2_ = (ushort)buildingID;
    tile = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + y].addXgetTile +
           DAT_TileMapState.buildingX + x;
    *piVar2 = tile;
    DAT_TileMapState.BuildingLayer[tile] = (ushort)averageHeight;
    DAT_TileMapState.BuildingWasLayer[tile] = (uchar)buildingType;
    DAT_TileMapState.ChangedLayer[tile] = 2;
    if (DAT_TerrainDefinedData.DrawbridgeTileMoatProperty[iVar1] != 0) {
      DAT_TileMapState.LogicLayer[tile] = DAT_TileMapState.LogicLayer[tile] | 0x400;
    }
    if (*orientation == 0) {
      DAT_TileMapState.LogicLayer[tile] = DAT_TileMapState.LogicLayer[tile] & 0xbfffffff;
    }
    else {
      createMoatData(&DAT_TileMapState,playerID,DAT_TileMapState.buildingX + x,
                     DAT_TileMapState.buildingY + y,1);
      DAT_TileMapState.LogicLayer[tile] = DAT_TileMapState.LogicLayer[tile] & 0xbfffffff;
      setMoatVisualStateAtTile(&DAT_TileMapState,tile,0);
      DAT_TileMapState.HeightLayer[tile] = 0;
    }
    orientation = orientation + 1;
    iVar1 = iVar1 + 1;
    piVar2 = piVar2 + 1;
  } while (iVar1 < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(buildingID);
  updatePathLinkagesForBuilding(this_00,buildingID);
  return;
}


// ================= _HoldStrong::Map::TileMapState::placeBuilding @ 005162d0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::placeBuilding
          (TileMapState *this,PlayerID playerID,int x,int y,MappersEnum cbt,int buildingSize,
          int buildingOrientation)

{
  int x_00;
  int yPosition_param;
  ushort uVar1;
  BuildingType type;
  BOOLEnum BVar2;
  int treeID;
  uint uVar3;
  BuildingType buildingType;
  int iVar4;
  int iVar5;
  int *piVar6;
  int local_4;
  
  yPosition_param = y;
  x_00 = x;
  iVar4 = (int)(short)cbt;
  local_4 = 0;
  if (DAT_TileMapState.field122_0x554930 == 0) {
    if (buildingOrientation == 0xf) {
      DAT_TileMapState.DAT_TempBuildingRotation = 0;
    }
    else {
      DAT_TileMapState.DAT_TempBuildingRotation = buildingOrientation / 2;
    }
    checkBuildingCanBePlacedHere(&DAT_TileMapState,playerID,x,y,cbt,buildingSize);
    if (DAT_TileMapState.buildingPlacementFail != FALSE) {
      return;
    }
  }
  DAT_TileMapState.field122_0x554930 = 0;
  uVar1 = Buildings::BuildingsState::convertCommandBuildingTypeToBuildingType(iVar4);
  type = (BuildingType)uVar1;
  if (DAT_GameCore.gameMode_2 == GM_CRUSADER_TUTORIAL) {
    BVar2 = Game::Tutorial_IsActionAllowed(2,(int)(short)uVar1);
    if (BVar2 == FALSE) {
      Global::SetTutorialHintActiveWithTimestamp();
      return;
    }
    Global::SetTutorialBuildingActionState(7,(int)(short)uVar1);
  }
  y = 0;
  do {
    getBuildingSizeIndexMappingData(y,buildingSize);
    iVar5 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + yPosition_param].
            addXgetTile + DAT_TileMapState.buildingX + x;
    if ((DAT_GameCore.gameMode_2 == GM_SIEGE_THAT) &&
       ((DAT_TileMapState.LogicLayer[iVar5] & 0x100U) != 0)) {
      piVar6 = DAT_GameState.playerDataArray[playerID].startResources + 4;
      *piVar6 = *piVar6 + 1;
    }
    if (((DAT_TileMapState.LogicLayer[iVar5] & 0x80) != 0) &&
       (1999 < (short)DAT_TileMapState.OrganismLayer[iVar5])) {
      LandscapeState::removeRock
                (&DAT_LandscapeState,(short)DAT_TileMapState.OrganismLayer[iVar5] + -2000);
      getBuildingSizeIndexMappingData(y,buildingSize);
      Navigation::PathFindingState::updateWalkAndPathLayer
                (&DAT_PathFindingState,8,DAT_TileMapState.buildingX + x,
                 DAT_TileMapState.buildingY + yPosition_param);
    }
    DAT_TileMapState.LogicLayer[iVar5] = DAT_TileMapState.LogicLayer[iVar5] & 0xffbef4f7;
    DAT_TileMapState.HeightLayer[iVar5] = DAT_TileMapState.DefaultHeightLayer[iVar5];
    DAT_TileMapState.DamageLayer[iVar5] = 0;
    if (((DAT_TileMapState.LogicLayer[iVar5] & 0x1000U) != 0) &&
       (treeID = (int)(short)DAT_TileMapState.OrganismLayer[iVar5], treeID < 2000)) {
      switch(DAT_LandscapeState.trees[treeID].treeType) {
      case 5:
      case 6:
      case 7:
      case 8:
      case 9:
      case 10:
      case 0xb:
      case 0xc:
      case 0xd:
      case 0xe:
      case 0x10:
      case 0x11:
      case 0x12:
      case 0x13:
        LandscapeState::removeTree(&DAT_LandscapeState,treeID);
        Navigation::PathFindingState::updateWalkAndPathLayer
                  (&DAT_PathFindingState,3,x,yPosition_param);
        break;
      default:
        LandscapeState::removeTree(&DAT_LandscapeState,treeID);
        Navigation::PathFindingState::updateWalkAndPathLayer
                  (&DAT_PathFindingState,3,x,yPosition_param);
      }
      getBuildingSizeIndexMappingData(y,buildingSize);
    }
    if ((int)(short)DAT_TileMapState.UnitLayer[iVar5] != 0) {
      switch(uVar1) {
      case 0x2d:
      case 0x2e:
      case 0x31:
      case 0x33:
      case 0x35:
      case 0x37:
      case 0x38:
      case 0x39:
      case 0x3a:
      case 0x3b:
      case 0x43:
      case 0x44:
      case 0x45:
      case 0x4a:
      case 0x4b:
      case 0x4c:
      case 0x4d:
      case 0x4e:
        break;
      default:
        Units::UnitsState::deleteUnit(&DAT_UnitsState,(int)(short)DAT_TileMapState.UnitLayer[iVar5])
        ;
      }
    }
    if ((DAT_TileMapState.LogicLayer[iVar5] & 0x40004000U) != 0) {
      clearMoatDataAtTile(&DAT_TileMapState,DAT_TileMapState.buildingX + x,
                          DAT_TileMapState.buildingY + yPosition_param);
      DAT_TileMapState.LogicLayer[iVar5] = DAT_TileMapState.LogicLayer[iVar5] & 0xbfffbfff;
    }
    DAT_TileMapState.MiscDisplayLayer[iVar5] = DAT_TileMapState.MiscDisplayLayer[iVar5] & 0xfc3f;
    y = y + 1;
    DAT_PathFindingState.toggleUpdateSeparateAreaTileMap = 1;
    DAT_TileMapState.field204_0x554a30 = 1;
  } while (y < DAT_TileMapState.constructionTileCount);
  iVar5 = 0;
                    /* /* 
                       These parameters now become min and max height on the terrain covered by the
                       building 
                       */ */
  y = 1000;
  x = 0;
  do {
    getBuildingSizeIndexMappingData(iVar5,buildingSize);
    uVar3 = (uint)DAT_TileMapState.HeightLayer
                  [DAT_ViewportRenderState.translationMatrix
                   [DAT_TileMapState.buildingY + yPosition_param].addXgetTile +
                   DAT_TileMapState.buildingX + x_00];
    if ((uint)x < uVar3) {
      x = uVar3;
    }
    if (uVar3 < (uint)y) {
      y = uVar3;
    }
    iVar5 = iVar5 + 1;
  } while (iVar5 < DAT_TileMapState.constructionTileCount);
  piVar6 = (int *)((x - y) / 2 + y);
  if ((uVar1 == 0x32) && (playerID == DAT_GameSynchronyState.currentPlayerSlotID)) {
    Units::TribesState::playTunnelerCommandSpeech(&DAT_TribesState);
  }
  buildingType = (BuildingType)(short)uVar1;
  switch(buildingType) {
  case BT_MERCENARYPOST:
  case BT_BARRACKS:
    placeBarracks(&DAT_TileMapState,playerID,x_00,(int *)yPosition_param,type,buildingSize,
                  buildingOrientation,piVar6);
    break;
  case BT_STOCKPILE:
    placeStockpile(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,
                   buildingOrientation,(int)piVar6);
    break;
  default:
    placeWorkshopOrHovel
              (&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,buildingOrientation
               ,piVar6);
    break;
  case BT_QUARRY:
    placeQuarry(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,
                buildingOrientation,(uint)piVar6);
    break;
  case BT_ENGINEERSGUILD:
    placeEngineersguild(&DAT_TileMapState,playerID,(int *)x_00,yPosition_param,type,buildingSize,
                        buildingOrientation,piVar6);
    break;
  case BT_TUNNELERSGUILD:
    placeTunnelersguild(&DAT_TileMapState,playerID,(int *)x_00,yPosition_param,type,buildingSize,
                        buildingOrientation,piVar6);
    break;
  case BT_OILSMELTER:
    placeOilsmelter(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,
                    buildingOrientation,piVar6);
    break;
  case BT_WHEATFARM:
    placeWheatfarm(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,
                   buildingOrientation,piVar6);
    break;
  case BT_HOPFARM:
    placeHopfarm(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,
                 buildingOrientation,(int)piVar6);
    break;
  case BT_APPLEFARM:
    placeApplefarm(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,
                   buildingOrientation,piVar6);
    break;
  case BT_DAIRYFARM:
    placeDairyfarm(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,
                   (int *)buildingOrientation,piVar6);
    break;
  case BT_UNKNOWN1:
    stampBuildingOntoTileMap
              (&DAT_TileMapState,playerID,x_00,yPosition_param,type,iVar4 + -0xf8,buildingSize,
               buildingOrientation,piVar6);
    break;
  case BT_MANORHOUSE:
  case BT_STONEKEEP:
  case BT_STRONGHOLD:
  case BT_KEEPFOUR:
  case BT_KEEPFIVE:
    placeKeep(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,buildingOrientation,
              (int)piVar6);
    break;
  case BT_GATEHOUSELARGE:
    placeGatehouseLarge(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,
                        buildingOrientation,piVar6);
    break;
  case BT_GATEHOUSESMALL:
    placeGatehouseSmall(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,
                        buildingOrientation,piVar6);
    break;
  case BT_WOODGATE1:
    break;
  case BT_DRAWBRIDGE:
    placeDrawbridge(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,
                    (int *)buildingOrientation,piVar6);
    break;
  case BT_FIREBALLISTA:
  case BT_CATAPULT:
  case BT_TREBUCHET:
  case BT_BATTERINGRAM:
  case BT_SIEGETOWER:
  case BT_SHIELD:
    placeSiegeTent(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,
                   buildingOrientation,piVar6);
    break;
  case BT_GARDEN:
    placePositiveFearfactor
              (&DAT_TileMapState,playerID,x_00,yPosition_param,type,iVar4 + -0xa0,buildingSize,
               buildingOrientation,piVar6);
    break;
  case BT_KILLINGPIT:
    placeKillingPit(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,
                    buildingOrientation,(int)piVar6);
    break;
  case BT_PITCHDITCH:
    local_4 = placePitchDitch(&DAT_TileMapState,playerID,x_00,yPosition_param);
    break;
  case BT_SIEGETOWER_PLACED:
    placeSiegetowerPlaced
              (&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,buildingOrientation
               ,piVar6);
    break;
  case BT_TOWER1:
  case BT_TOWER2:
  case BT_TOWER3:
  case BT_TOWER4:
  case BT_TOWER5:
    placeTower(&DAT_TileMapState,playerID,x_00,yPosition_param,type,buildingSize,buildingOrientation
               ,piVar6);
    break;
  case BT_CESSPIT:
    placePositiveFearfactor
              (&DAT_TileMapState,playerID,x_00,yPosition_param,type,iVar4 + -0x12d,buildingSize,
               buildingOrientation,piVar6);
    break;
  case BT_STATUE:
    placePositiveFearfactor
              (&DAT_TileMapState,playerID,x_00,yPosition_param,type,iVar4 + -0x139,buildingSize,
               buildingOrientation,piVar6);
    break;
  case BT_SHRINE:
    placePositiveFearfactor
              (&DAT_TileMapState,playerID,x_00,yPosition_param,type,iVar4 + -0x13e,buildingSize,
               buildingOrientation,piVar6);
    break;
  case BT_POND:
    placePositiveFearfactor
              (&DAT_TileMapState,playerID,x_00,yPosition_param,type,iVar4 + -0x145,buildingSize,
               buildingOrientation,piVar6);
  }
                    /* /*** Now PlacedBuildingID has been set ***/ */
  if (playerID == DAT_GameSynchronyState.currentPlayerSlotID) {
    if (uVar1 == 0x44) {
      if (local_4 != 0) {
        WallAndPitchState::placePitchDitch(&DAT_WallAndPitchState,local_4);
      }
    }
    else {
      WallAndPitchState::startBuildingDestructionConfirmation
                (&DAT_WallAndPitchState,DAT_TileMapState.placedBuildingID);
    }
  }
  Buildings::BuildingsState::processPlacementResourceLossForBuildingType
            (&DAT_BuildingsState,playerID,buildingType,0);
  uVar3 = Buildings::BuildingsState::hasLessWoodThanTheCostOfAWoodcuttersHutAndNoWoodcutters
                    (&DAT_BuildingsState,playerID,buildingType);
  if (uVar3 != 0) {
    DAT_BuildingsState.buildings[DAT_TileMapState.placedBuildingID].field230_0x288 = 1;
  }
  UI::MinimapViewState::triggerMinimapRedraw(&DAT_MinimapViewState);
  if (buildingSize < 6) {
    iVar4 = 9;
  }
  else {
    iVar4 = buildingSize + 5;
  }
  Navigation::PathFindingState::updateWalkAndPathLayer
            (&DAT_PathFindingState,iVar4,x_00,yPosition_param);
  DAT_PathFindingState.toggleUpdateSeparateAreaTileMap = 1;
  DAT_TileMapState.field204_0x554a30 = 1;
  if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
    DAT_TileMapState.forceUpdateMacroLayerFlag = 1;
    DAT_TileMapState.field68_0x55487c = 200;
  }
  return;
}

