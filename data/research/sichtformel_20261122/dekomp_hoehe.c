// ================= returnSomeHeight @ 004ff990 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

uint __thiscall
_HoldStrong::Map::TileMapState::returnSomeHeight(TileMapState *this,int tile,int param_2)

{
  short sVar1;
  uint uVar2;
  int iVar3;
  int iVar4;
  
  uVar2 = DAT_TileMapState.LogicLayer[tile];
  iVar3 = 0;
  if ((uVar2 & 0x10000000) != 0) {
    iVar3 = (int)(short)DAT_TileMapState.BuildingLayer[tile];
switchD_004ff9f9_caseD_28:
    iVar3 = Buildings::BuildingsState::getBuildingHeightForBuildingID(iVar3);
    return (uint)DAT_TileMapState.HeightLayer[tile] + iVar3;
  }
  if ((uVar2 & 0x400) == 0) {
    if ((((char)uVar2 < '\0') && ((uVar2 & 0x100) == 0)) &&
       (1999 < (short)DAT_TileMapState.OrganismLayer[tile])) {
      sVar1 = (&DAT_LandscapeState.trees[0x636].treeTypeBasedValue1)
              [(short)DAT_TileMapState.OrganismLayer[tile] * 0x10];
      if (0xc < sVar1) {
        return DAT_TileMapState.HeightLayer[tile] + 0x46;
      }
      if (8 < sVar1) {
        iVar3 = 0x32;
      }
    }
    return (uint)DAT_TileMapState.HeightLayer[tile] + iVar3;
  }
  iVar3 = (int)(short)DAT_TileMapState.BuildingLayer[tile];
  iVar4 = (int)(short)DAT_BuildingsState.buildings[iVar3].buildingType;
  switch(iVar4) {
  case 7:
    if (param_2 != 0) {
      return (uint)DAT_TileMapState.HeightLayer[tile];
    }
  default:
    return (uint)DAT_TileMapState.HeightLayer[tile] +
           DAT_BuildingDefinedData.DAT_BuildingHeights[iVar4];
  case 0x28:
  case 0x29:
  case 0x2a:
  case 0x2b:
  case 0x2c:
    goto switchD_004ff9f9_caseD_28;
  case 0x2d:
  case 0x2e:
  case 0x3d:
  case 0x4a:
  case 0x4b:
  case 0x4c:
  case 0x4d:
  case 0x4e:
    iVar3 = Buildings::BuildingsState::getBuildingHeightForBuildingID(iVar3);
    return (uint)DAT_TileMapState.HeightLayer[tile] + iVar3 + 10;
  }
}



