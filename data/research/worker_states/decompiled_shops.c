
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

