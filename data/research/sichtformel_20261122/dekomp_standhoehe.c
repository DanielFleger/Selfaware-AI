// ================= recomputeUnitStandingHeight @ 0052f0d0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Units::UnitsState::recomputeUnitStandingHeight(UnitsState *this,int unitID)

{
  short *psVar1;
  int iVar2;
  uint uVar3;
  short sVar4;
  undefined4 uVar5;
  int buildingID;
  
  iVar2 = DAT_UnitsState.units[unitID].tile;
  uVar3 = DAT_TileMapState.LogicLayer[iVar2];
  buildingID = (int)(short)DAT_TileMapState.BuildingLayer[iVar2];
  DAT_UnitsState.units[unitID].buildingHeight = 0;
  DAT_UnitsState.units[unitID].field61_0x84 = 0;
  if ((uVar3 & 0x10010d00) == 0) {
    if (buildingID == 0) {
      if (DAT_UnitsState.units[unitID].wasOnStoneGate != 0) {
        DAT_UnitsState.units[unitID].terrainOrClimbHeight =
             (ushort)DAT_TileMapState.HeightLayer[iVar2];
        DAT_UnitsState.units[unitID].wasOnStoneGate = 0;
      }
    }
    else if (DAT_BuildingsState.buildings[buildingID].buildingType == BT_DRAWBRIDGE) {
      DAT_UnitsState.units[unitID].buildingHeight =
           8 - DAT_UnitsState.units[unitID].terrainOrClimbHeight;
    }
  }
  else if ((uVar3 & 0x800) == 0) {
    if ((uVar3 & 0x100) == 0) {
      if ((uVar3 & 0x400) == 0) {
        if ((uVar3 & 0x10000000) != 0) {
          if ((DAT_UnitsState.units[unitID].unknownCountdown_0x402 == 0) &&
             (DAT_UnitsState.units[unitID].unitType != UT_S_TOWER)) {
            sVar4 = Buildings::BuildingsState::getBuildingHeightForBuildingID(buildingID);
            DAT_UnitsState.units[unitID].buildingHeight = sVar4;
          }
          uVar5 = Buildings::BuildingsState::getBuildingHeightForBuildingID2
                            (&DAT_BuildingsState,buildingID);
          DAT_UnitsState.units[unitID].field61_0x84 = (short)uVar5;
          DAT_UnitsState.units[unitID].terrainOrClimbHeight =
               DAT_BuildingsState.buildings[buildingID].terrainHeightUnk;
        }
      }
      else {
        DAT_UnitsState.units[unitID].buildingHeight = 2;
      }
    }
    else if (buildingID == 0) {
      DAT_UnitsState.units[unitID].buildingHeight = 4;
    }
    else if (DAT_UnitsState.units[unitID].unknownCountdown_0x402 == 0) {
      DAT_UnitsState.units[unitID].buildingHeight = 0x28;
    }
    else {
      sVar4 = DAT_UnitsState.units[unitID].terrainOrClimbHeight;
      DAT_UnitsState.units[unitID].buildingHeight = -0x5a;
      if (sVar4 + -0x5a < 8) {
        DAT_UnitsState.units[unitID].buildingHeight = 0;
      }
      DAT_UnitsState.units[unitID].wasOnStoneGate = 1;
    }
  }
  else {
    DAT_UnitsState.units[unitID].buildingHeight = 0xc;
  }
  sVar4 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].field323_0x418;
  if (sVar4 != 0) {
    psVar1 = &DAT_UnitsState.units[unitID].buildingHeight;
    *psVar1 = *psVar1 + sVar4;
  }
  return;
}



