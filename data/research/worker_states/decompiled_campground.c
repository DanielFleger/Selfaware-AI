
// ================= _HoldStrong::Global::UpdateCampGround @ 00418100 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateCampGround(void)

{
  int *piVar1;
  short sVar2;
  uint uVar3;
  int iVar4;
  short sVar5;
  int iVar6;
  int iVar7;
  
  iVar6 = DAT_CurrentBuildingID;
  sVar5 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIncrement = 1;
  if ((char)DAT_BuildingDefinedData.field96_0x5a4c
            [DAT_BuildingsState.buildings[iVar6].animationIndex] < '\x01') {
    DAT_BuildingsState.buildings[iVar6].animationIndex = 0;
    piVar1 = &DAT_BuildingsState.buildings[iVar6].field13_0x28;
    *piVar1 = *piVar1 + 1;
    DAT_SFX_Interval_Campfire = DAT_SFX_Interval_Campfire + 1;
    DAT_BuildingsState.buildings[iVar6].field14_0x2c = 1;
    if (0 < DAT_SFX_Interval_Campfire) {
      DAT_SFX_Interval_Campfire = 0;
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar6].x,
                 (int)(short)DAT_BuildingsState.buildings[iVar6].y,FX_CAMPFIRE);
      iVar6 = DAT_CurrentBuildingID;
    }
  }
  if ((DAT_ViewportRenderState.viewportState.mouseAtomRefFloorTile == 0) ||
     ((short)DAT_TileMapState.BuildingLayer
             [DAT_ViewportRenderState.viewportState.mouseAtomRefFloorTile] != iVar6)) {
    DAT_BuildingsState.buildings[iVar6].displayOwnerFlag = 0;
  }
  else {
    DAT_BuildingsState.buildings[iVar6].displayOwnerFlag = 1;
  }
  iVar7 = DAT_GameState.playerDataArray[sVar5].vclock;
  DAT_BuildingsState.buildings[iVar6].campgroundVclock = iVar7;
  if (iVar7 < 0) {
    DAT_BuildingsState.buildings[iVar6].campgroundVclock = 0;
  }
  else if (4000 < iVar7) {
    DAT_BuildingsState.buildings[iVar6].campgroundVclock = 4000;
  }
  iVar4 = DAT_BuildingsState.buildings[iVar6].campgroundVclock / 0x28;
  iVar7 = iVar4 + -0x32;
  DAT_BuildingsState.buildings[iVar6].campgroundVclock = iVar7;
  if (iVar7 < 0) {
    DAT_BuildingsState.buildings[iVar6].field20_0x38 =
         *(int *)((int)&DAT_BuildingDefinedData + iVar7 * -4 + 0xa46c) + 0x33;
  }
  else {
    DAT_BuildingsState.buildings[iVar6].field20_0x38 =
         DAT_BuildingDefinedData.field413_0xa04c[0xc][iVar4 + 6];
  }
  if (DAT_BuildingsState.buildings[iVar6].field219_0x270 == 0) {
    if (DAT_BuildingsState.buildings[iVar6].field220_0x272 != 0) {
      if (DAT_BuildingsState.buildings[iVar6].renderAnimation == 0) {
        if (0x27 < DAT_BuildingsState.buildings[iVar6].field40_0x88) {
          DAT_BuildingsState.buildings[iVar6].renderAnimation = 1;
        }
        goto LAB_0041827d;
      }
      goto LAB_00418285;
    }
    if (DAT_BuildingsState.buildings[iVar6].renderAnimation != 0) {
      if (DAT_BuildingsState.buildings[iVar6].field40_0x88 < 1) {
        DAT_BuildingsState.buildings[iVar6].renderAnimation = 0;
      }
      piVar1 = &DAT_BuildingsState.buildings[iVar6].field40_0x88;
      *piVar1 = *piVar1 + -1;
      goto LAB_004182b0;
    }
    DAT_BuildingsState.buildings[iVar6].field40_0x88 = 0;
  }
  else {
    if (DAT_BuildingsState.buildings[iVar6].renderAnimation == 0) {
      if (DAT_BuildingsState.buildings[iVar6].field40_0x88 < 0x28) {
LAB_0041827d:
        piVar1 = &DAT_BuildingsState.buildings[iVar6].field40_0x88;
        *piVar1 = *piVar1 + 1;
      }
      else {
        DAT_BuildingsState.buildings[iVar6].renderAnimation = 1;
        piVar1 = &DAT_BuildingsState.buildings[iVar6].field40_0x88;
        *piVar1 = *piVar1 + 1;
      }
    }
    else {
LAB_00418285:
      DAT_BuildingsState.buildings[iVar6].field40_0x88 = 0x28;
    }
LAB_004182b0:
    DAT_BuildingsState.buildings[iVar6].animationFrame =
         (char)DAT_BuildingDefinedData.field96_0x5a4c
               [DAT_BuildingsState.buildings[iVar6].animationIndex] + 0xb;
  }
  sVar5 = DAT_BuildingsState.buildings[iVar6].field219_0x270;
  if (sVar5 < 2) {
    DAT_BuildingsState.buildings[iVar6].field221_0x274 = 1;
    DAT_BuildingsState.buildings[iVar6].field222_0x276 = 1;
    goto LAB_00418476;
  }
  if (sVar5 < 5) {
    DAT_BuildingsState.buildings[iVar6].field221_0x274 = 3;
    DAT_BuildingsState.buildings[iVar6].field222_0x276 = 3;
    goto LAB_00418476;
  }
  sVar2 = DAT_BuildingsState.buildings[iVar6].field221_0x274;
  if (sVar2 == 3) {
    if (1000 < (int)DAT_BuildingsState.buildings[iVar6].timeAlive) {
      DAT_BuildingsState.buildings[iVar6].timeAlive = 0;
      DAT_BuildingsState.buildings[iVar6].field222_0x276 =
           DAT_BuildingsState.buildings[iVar6].field221_0x274;
      DAT_BuildingsState.buildings[iVar6].field221_0x274 = 5;
      DAT_BuildingsState.buildings[iVar6].buildingProgress = 0;
    }
    goto LAB_00418476;
  }
  if (sVar2 == 2) {
    if (200 < (int)DAT_BuildingsState.buildings[iVar6].timeAlive) {
      DAT_BuildingsState.buildings[iVar6].timeAlive = 0;
      DAT_BuildingsState.buildings[iVar6].field222_0x276 =
           DAT_BuildingsState.buildings[iVar6].field221_0x274;
      DAT_BuildingsState.buildings[iVar6].field221_0x274 = 4;
      DAT_BuildingsState.buildings[iVar6].buildingProgress = 0;
    }
    goto LAB_00418476;
  }
  if (sVar2 == 4) {
    if (600 < (int)DAT_BuildingsState.buildings[iVar6].timeAlive) {
      DAT_BuildingsState.buildings[iVar6].timeAlive = 0;
      DAT_BuildingsState.buildings[iVar6].field222_0x276 =
           DAT_BuildingsState.buildings[iVar6].field221_0x274;
      DAT_BuildingsState.buildings[iVar6].field221_0x274 = 3;
      DAT_BuildingsState.buildings[iVar6].buildingProgress = 0;
    }
    goto LAB_00418476;
  }
  if (sVar2 == 5) {
    uVar3 = DAT_BuildingsState.buildings[iVar6].timeAlive;
    if (uVar3 != 1) {
      if ((int)uVar3 < 0x12d) goto LAB_00418476;
      DAT_BuildingsState.buildings[iVar6].timeAlive = 0;
      piVar1 = &DAT_BuildingsState.buildings[iVar6].buildingProgress;
      *piVar1 = *piVar1 + 1;
      if (DAT_BuildingsState.buildings[iVar6].buildingProgress < 6) {
LAB_0041845a:
        sVar5 = DAT_BuildingsState.buildings[iVar6].field221_0x274;
      }
      else {
        sVar5 = 6;
        DAT_BuildingsState.buildings[iVar6].buildingProgress = 0;
      }
LAB_00418461:
      DAT_BuildingsState.buildings[iVar6].field222_0x276 =
           DAT_BuildingsState.buildings[iVar6].field221_0x274;
      DAT_BuildingsState.buildings[iVar6].field221_0x274 = sVar5;
      goto LAB_00418476;
    }
    iVar7 = 1;
  }
  else {
    if (sVar2 != 6) goto LAB_00418476;
    uVar3 = DAT_BuildingsState.buildings[iVar6].timeAlive;
    if (uVar3 != 1) {
      if ((int)uVar3 < 0x51) goto LAB_00418476;
      DAT_BuildingsState.buildings[iVar6].timeAlive = 0;
      piVar1 = &DAT_BuildingsState.buildings[iVar6].buildingProgress;
      *piVar1 = *piVar1 + 1;
      if (DAT_BuildingsState.buildings[iVar6].buildingProgress < 0xd) goto LAB_0041845a;
      sVar5 = 2;
      DAT_BuildingsState.buildings[iVar6].buildingProgress = 0;
      goto LAB_00418461;
    }
    iVar7 = 100;
  }
  Map::Units::TribesState::updatePeasantSeatingAtBuilding(&DAT_TribesState,iVar6,(int)sVar5,iVar7);
  iVar6 = DAT_CurrentBuildingID;
LAB_00418476:
  DAT_BuildingsState.buildings[iVar6].field219_0x270 = 0;
  DAT_BuildingsState.buildings[iVar6].field220_0x272 = 0;
  return;
}

