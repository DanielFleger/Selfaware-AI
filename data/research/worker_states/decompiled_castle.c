
// ================= _HoldStrong::Global::UpdateMercenaryPost @ 004113c0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateMercenaryPost(void)

{
  int *piVar1;
  int iVar2;
  
  iVar2 = DAT_CurrentBuildingID;
  piVar1 = &DAT_GameState.playerDataArray[DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner]
            .someCount04;
  *piVar1 = *piVar1 + 5;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar2);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar2 = DAT_CurrentBuildingID;
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].displayOwnerFlag = 1;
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
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field39_0x84 = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateBarracks @ 00411480 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBarracks(void)

{
  int *piVar1;
  int iVar2;
  
  iVar2 = DAT_CurrentBuildingID;
  piVar1 = &DAT_GameState.playerDataArray[DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner]
            .someCount04;
  *piVar1 = *piVar1 + 10;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar2);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar2 = DAT_CurrentBuildingID;
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].displayOwnerFlag = 1;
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
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field39_0x84 = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateOutpostBuilding @ 00411540 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateOutpostBuilding(void)

{
  char *pcVar1;
  short sVar2;
  short sVar3;
  ushort uVar4;
  GameModeInt GVar5;
  int iVar6;
  int iVar7;
  int iVar8;
  int iVar9;
  int iVar10;
  UnitType UVar11;
  short *psVar12;
  uint uVar13;
  int *piVar14;
  int _tribeID;
  char *local_18;
  uint local_14;
  int local_10;
  int local_c;
  ushort local_8;
  int local_4;
  
  iVar9 = DAT_CurrentBuildingID;
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  piVar14 = &DAT_GameState.playerDataArray[sVar2].someCount04;
  *piVar14 = *piVar14 + 10;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar9);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  GVar5 = DAT_GameSynchronyState.currentGameMode;
  iVar9 = DAT_CurrentBuildingID;
  if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field39_0x84 = 0;
  }
  else {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].displayOwnerFlag = 1;
    piVar14 = &DAT_BuildingsState.buildings[iVar9].ownerFlagFrame;
    *piVar14 = *piVar14 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [DAT_BuildingsState.buildings[iVar9].ownerFlagFrame / 2] < '\x01') {
      DAT_BuildingsState.buildings[iVar9].ownerFlagFrame = 0;
    }
    DAT_BuildingsState.buildings[iVar9].field39_0x84 =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [DAT_BuildingsState.buildings[iVar9].ownerFlagFrame / 2];
  }
  if (DAT_GameCore.gameMode_2 == GM_EDITOR) {
    return;
  }
  if (((GVar5 != GM_SOLITARY) && (GVar5 != GM_SKIRMISH_SINGLE_PLAYER)) &&
     (DAT_GameState.mapAndTime.totalNoRushTicks != 0)) {
    return;
  }
  if (DAT_BuildingsState.buildings[iVar9].field_0x314 == '\0') {
    DAT_BuildingsState.buildings[iVar9].field_0x314 = 1;
    iVar6 = (int)DAT_BuildingsState.buildings[iVar9].widthOrHeight / 2;
    iVar10 = (short)DAT_BuildingsState.buildings[iVar9].x + iVar6;
    iVar6 = iVar6 + (short)DAT_BuildingsState.buildings[iVar9].y;
    iVar8 = iVar10 + 8;
    uVar13 = iVar10 - 8;
    if ((int)uVar13 < iVar8) {
      local_18 = (char *)((int)&DAT_ViewportRenderState + uVar13 * 0x191 + 0xc0);
      do {
        if (iVar6 + -8 < iVar6 + 8) {
          piVar14 = &DAT_ViewportRenderState.translationMatrix[iVar6 + -8].addXgetTile;
          iVar10 = (iVar6 + 8) - (iVar6 + -8);
          do {
            if (((uVar13 < 400) && (*local_18 != '\0')) &&
               (iVar7 = (int)(short)DAT_TileMapState.UnitLayer[*piVar14 + uVar13], iVar7 != 0)) {
              sVar3 = DAT_BuildingsState.buildings[iVar9].owner;
              do {
                if (DAT_UnitsState.units[iVar7].owner == sVar3) {
                  DAT_UnitsState.units[iVar7].aiUnitBehaviourType = 0x32;
                }
                iVar7 = (int)(short)DAT_UnitsState.units[iVar7].nextUnitOnTheSameTile;
              } while (iVar7 != 0);
            }
            piVar14 = piVar14 + 3;
            iVar10 = iVar10 + -1;
          } while (iVar10 != 0);
        }
        local_18 = local_18 + 0x191;
        uVar13 = uVar13 + 1;
      } while ((int)uVar13 < iVar8);
    }
  }
  sVar3 = DAT_BuildingsState.buildings[iVar9].outpostRelatedUnk3;
  if (0 < sVar3) {
    DAT_BuildingsState.buildings[iVar9].outpostRelatedUnk3 = sVar3 + -1;
  }
  _tribeID = (int)DAT_BuildingsState.buildings[iVar9].tribeID;
  local_10 = (int)DAT_BuildingsState.buildings[iVar9].field297_0x30c;
  if ((_tribeID != 0) &&
     (DAT_TribesState.tribes[_tribeID].uid != DAT_BuildingsState.buildings[iVar9].tribeUID)) {
    _tribeID = 0;
  }
  if (DAT_BuildingsState.buildings[iVar9].randomOutpostField < '\x01') {
    uVar13 = (int)SEC_RNG.currentNumber2 & 0x80000001;
    if ((int)uVar13 < 0) {
      uVar13 = (uVar13 - 1 | 0xfffffffe) + 1;
    }
    DAT_BuildingsState.buildings[iVar9].randomOutpostField = (char)uVar13 + '\x06';
    Random::RNG::nextRandomNumber2(&SEC_RNG);
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].outpostRelatedUnk4 = 0x4b0;
  }
  else {
    psVar12 = &DAT_BuildingsState.buildings[iVar9].outpostRelatedUnk4;
    *psVar12 = *psVar12 + -1;
    iVar8 = DAT_CurrentBuildingID;
    if (DAT_BuildingsState.buildings[iVar9].outpostRelatedUnk4 < 0) {
      DAT_BuildingsState.buildings[iVar9].outpostRelatedUnk4 = 0x4b0;
      sVar3 = DAT_BuildingsState.buildings[iVar8].insideUnitID1;
      iVar6 = 0;
      if ((0 < sVar3) &&
         (DAT_UnitsState.units[sVar3].uid == DAT_BuildingsState.buildings[iVar8].insideUnitUID1)) {
        iVar6 = 1;
      }
      sVar3 = DAT_BuildingsState.buildings[iVar8].workerID[0];
      if ((0 < sVar3) &&
         (DAT_UnitsState.units[sVar3].uid == DAT_BuildingsState.buildings[iVar8].workerUID[0])) {
        iVar6 = iVar6 + 1;
      }
      sVar3 = DAT_BuildingsState.buildings[iVar8].insideUnitID2;
      if ((0 < sVar3) &&
         (DAT_UnitsState.units[sVar3].uid == DAT_BuildingsState.buildings[iVar8].insideUnitUID2)) {
        iVar6 = iVar6 + 1;
      }
      sVar3 = DAT_BuildingsState.buildings[iVar8].workerID[1];
      if ((0 < sVar3) &&
         (DAT_UnitsState.units[sVar3].uid == DAT_BuildingsState.buildings[iVar8].workerUID[1])) {
        iVar6 = iVar6 + 1;
      }
      sVar3 = DAT_BuildingsState.buildings[iVar8].insideUnitID3;
      if ((0 < sVar3) &&
         (DAT_UnitsState.units[sVar3].uid == DAT_BuildingsState.buildings[iVar8].insideUnitUID3)) {
        iVar6 = iVar6 + 1;
      }
      sVar3 = DAT_BuildingsState.buildings[iVar8].workerID[2];
      if ((0 < sVar3) &&
         (DAT_UnitsState.units[sVar3].uid == DAT_BuildingsState.buildings[iVar8].workerUID[2])) {
        iVar6 = iVar6 + 1;
      }
      sVar3 = DAT_BuildingsState.buildings[iVar8].insideUnitID4;
      if ((0 < sVar3) &&
         (DAT_UnitsState.units[sVar3].uid == DAT_BuildingsState.buildings[iVar8].insideUnitUID4)) {
        iVar6 = iVar6 + 1;
      }
      sVar3 = DAT_BuildingsState.buildings[iVar8].workerID[3];
      if ((0 < sVar3) &&
         (DAT_UnitsState.units[sVar3].uid == DAT_BuildingsState.buildings[iVar8].workerUID[3])) {
        iVar6 = iVar6 + 1;
      }
      if (iVar6 < DAT_BuildingsState.buildings[iVar9].randomOutpostField) {
                    /* european archer */
        UVar11 = UT_E_ARCHER;
        if (DAT_BuildingsState.buildings[iVar9].buildingType == BT_ARABIAN_OUTPOST) {
                    /* arabian archer */
          UVar11 = UT_A_ARCHER;
        }
        iVar8 = (int)DAT_BuildingsState.buildings[iVar9].owner;
                    /* spawn archer */
        iVar9 = Map::Units::UnitsState::spawnUnit
                          (&DAT_UnitsState,iVar8,iVar8,
                           DAT_BuildingsState.buildings[iVar9].buildingEntryX * 8,
                           DAT_BuildingsState.buildings[iVar9].buildingEntryY * 8,8,UVar11);
        if (iVar9 != 0) {
          DAT_UnitsState.units[iVar9].aiUnitBehaviourType = 0x32;
          DAT_UnitsState.units[iVar9].goToRallyPoint = 0;
          DAT_UnitsState.units[iVar9].state.generic = US_MOVE_TO_DESTINATION;
          local_18 = (char *)0xffffffff;
          local_14 = 0xffffffff;
          local_c = 0;
          do {
            iVar10 = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].widthOrHeight / 2 +
                     (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x;
            iVar6 = (int)SEC_RNG.currentNumber2 % 0xe;
            pcVar1 = (char *)(iVar10 + -7 + iVar6);
            Random::RNG::nextRandomNumber2(&SEC_RNG);
            iVar8 = (int)SEC_RNG.currentNumber2;
            iVar7 = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].widthOrHeight / 2 +
                    (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y;
            uVar13 = iVar7 + -7 + iVar8 % 0xe;
            Random::RNG::nextRandomNumber2(&SEC_RNG);
            if (((pcVar1 < 400) && (uVar13 < 400)) &&
               (*(char *)(uVar13 * 400 + 0x21aec98 + (int)pcVar1) != '\0')) {
              iVar8 = DAT_ViewportRenderState.translationMatrix[iVar8 % 0xe + iVar7 + -7].
                      addXgetTile;
              if (((int)(short)DAT_TileMapState.PathConnectionLayer
                               [DAT_ViewportRenderState.translationMatrix
                                [DAT_UnitsState.units[iVar9].y].addXgetTile +
                                (int)DAT_UnitsState.units[iVar9].x] ==
                   (int)(short)DAT_TileMapState.MacroLayer[iVar6 + iVar10 + iVar8 + 0x13a09]) ||
                 (iVar7 = Map::Navigation::PathFindingState::
                          calculateCanPlayerUnitsNavigateToAreaFromArea
                                    (&DAT_PathFindingState,(int)DAT_UnitsState.units[iVar9].owner,
                                     (int)(short)DAT_TileMapState.PathConnectionLayer
                                                 [DAT_ViewportRenderState.translationMatrix
                                                  [DAT_UnitsState.units[iVar9].y].addXgetTile +
                                                  (int)DAT_UnitsState.units[iVar9].x],
                                     (int)(short)DAT_TileMapState.MacroLayer
                                                 [iVar6 + iVar10 + iVar8 + 0x13a09],
                                     (int)DAT_UnitsState.units[iVar9].unitCanClimb), iVar7 != 0)) {
                if ((int)local_18 < 0) {
                  local_18 = pcVar1;
                  local_14 = uVar13;
                }
                if ((DAT_TileMapState.LogicLayer[iVar6 + iVar10 + iVar8 + -7] & 0x10000000U) != 0)
                break;
              }
            }
            local_c = local_c + 1;
            pcVar1 = local_18;
            uVar13 = local_14;
          } while (local_c < 0xf);
          local_14 = uVar13;
          local_18 = pcVar1;
          if (-1 < (int)local_18) {
            Map::Units::UnitsState::setDestinationForUnit
                      (&DAT_UnitsState,iVar9,(uint)local_18,local_14,0);
          }
          iVar8 = DAT_CurrentBuildingID;
          iVar6 = 0;
          psVar12 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].workerID;
          do {
            if ((psVar12[0xa1] < 1) ||
               (DAT_UnitsState.units[psVar12[0xa1]].uid !=
                *(int *)(DAT_BuildingsState.buildings[DAT_CurrentBuildingID].quarryLinkedOxTethers +
                        iVar6 * 2 + 0xf))) {
              iVar10 = DAT_UnitsState.units[iVar9].uid;
              DAT_BuildingsState.buildings[DAT_CurrentBuildingID].quarryLinkedOxTethers[iVar6 + 0xb]
                   = (short)iVar9;
              *(int *)(DAT_BuildingsState.buildings[iVar8].quarryLinkedOxTethers + iVar6 * 2 + 0xf)
                   = iVar10;
              break;
            }
            if ((*psVar12 < 1) ||
               (DAT_UnitsState.units[*psVar12].uid !=
                DAT_BuildingsState.buildings[DAT_CurrentBuildingID].workerUID[iVar6])) {
              iVar10 = DAT_UnitsState.units[iVar9].uid;
              DAT_BuildingsState.buildings[DAT_CurrentBuildingID].workerID[iVar6] = (short)iVar9;
              DAT_BuildingsState.buildings[iVar8].workerUID[iVar6] = iVar10;
              break;
            }
            iVar6 = iVar6 + 1;
            psVar12 = psVar12 + 1;
          } while (iVar6 < 4);
        }
      }
    }
  }
  iVar9 = DAT_CurrentBuildingID;
  if (_tribeID == 0) {
    iVar8 = 2000 - DAT_BuildingsState.buildings[DAT_CurrentBuildingID].outpostRelatedUnk06;
    if (((DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) ||
        (DAT_GameSynchronyState.currentGameMode == GM_SKIRMISH_SINGLE_PLAYER)) || (399 < iVar8)) {
      if (iVar8 < 100) {
        iVar8 = 100;
      }
    }
    else {
      iVar8 = 400;
    }
    psVar12 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field295_0x308;
    *psVar12 = *psVar12 + 1;
    if (DAT_BuildingsState.buildings[iVar9].field295_0x308 < iVar8) {
      return;
    }
    uVar4 = DAT_BuildingsState.buildings[iVar9].outpostRelatedUnk1;
    uVar13 = (uint)((uVar4 & 1) != 0);
    if ((uVar4 & 2) != 0) {
      uVar13 = uVar13 + 1;
    }
    if ((uVar4 & 4) != 0) {
      uVar13 = uVar13 + 1;
    }
    local_8 = uVar4 & 8;
    if ((uVar4 & 8) != 0) {
      uVar13 = uVar13 + 1;
    }
    local_c._0_2_ = uVar4 & 0x10;
    if ((uVar4 & 0x10) != 0) {
      uVar13 = uVar13 + 1;
    }
    local_10._0_2_ = uVar4 & 0x20;
    if ((uVar4 & 0x20) != 0) {
      uVar13 = uVar13 + 1;
    }
    local_14._0_2_ = uVar4 & 0x40;
    if ((uVar4 & 0x40) != 0) {
      uVar13 = uVar13 + 1;
    }
    local_18._0_2_ = uVar4 & 0x80;
    if ((uVar4 & 0x80) != 0) {
      uVar13 = uVar13 + 1;
    }
    if (uVar13 == 0) {
      return;
    }
    iVar6 = (int)SEC_RNG.currentNumber2 % (int)uVar13;
    Random::RNG::nextRandomNumber2(&SEC_RNG);
    iVar9 = DAT_CurrentBuildingID;
    iVar8 = 0;
    if ((uVar4 & 1) != 0) {
      if (iVar6 == 0) {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field297_0x30c = 0;
      }
      iVar8 = 1;
    }
    if ((uVar4 & 2) != 0) {
      if (iVar6 == iVar8) {
        DAT_BuildingsState.buildings[iVar9].field297_0x30c = 1;
      }
      iVar8 = iVar8 + 1;
    }
    if ((uVar4 & 4) != 0) {
      if (iVar6 == iVar8) {
        DAT_BuildingsState.buildings[iVar9].field297_0x30c = 2;
      }
      iVar8 = iVar8 + 1;
    }
    if (local_8 != 0) {
      if (iVar6 == iVar8) {
        DAT_BuildingsState.buildings[iVar9].field297_0x30c = 3;
      }
      iVar8 = iVar8 + 1;
    }
    if ((ushort)local_c != 0) {
      if (iVar6 == iVar8) {
        DAT_BuildingsState.buildings[iVar9].field297_0x30c = 4;
      }
      iVar8 = iVar8 + 1;
    }
    if ((ushort)local_10 != 0) {
      if (iVar6 == iVar8) {
        DAT_BuildingsState.buildings[iVar9].field297_0x30c = 5;
      }
      iVar8 = iVar8 + 1;
    }
    if ((ushort)local_14 != 0) {
      if (iVar6 == iVar8) {
        DAT_BuildingsState.buildings[iVar9].field297_0x30c = 6;
      }
      iVar8 = iVar8 + 1;
    }
    if (((ushort)local_18 != 0) && (iVar6 == iVar8)) {
      DAT_BuildingsState.buildings[iVar9].field297_0x30c = 7;
    }
    if (DAT_BuildingsState.buildings[iVar9].buildingType == BT_ARABIAN_OUTPOST) {
      psVar12 = &DAT_BuildingsState.buildings[iVar9].field297_0x30c;
      *psVar12 = *psVar12 + 8;
    }
    local_10 = (int)DAT_BuildingsState.buildings[iVar9].field297_0x30c;
    _tribeID = Map::Units::TribesState::createTribeForPlayer
                         (&DAT_TribesState,(int)DAT_BuildingsState.buildings[iVar9].owner);
    iVar9 = DAT_CurrentBuildingID;
    if (_tribeID < 1) {
      return;
    }
    iVar8 = DAT_TribesState.tribes[_tribeID].uid;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].tribeID = (short)_tribeID;
    DAT_BuildingsState.buildings[iVar9].tribeUID = iVar8;
    iVar6 = (int)SEC_RNG.currentNumber2;
    iVar8 = DAT_BuildingDefinedData.field413_0xa04c[local_10][3];
    sVar3 = DAT_BuildingsState.buildings[iVar9].outpostRelatedUnk2;
    DAT_TribesState.tribes[_tribeID].unitStance = USE_AGGRESSIVE;
    DAT_BuildingsState.buildings[iVar9].outpostRelatedUnk05 =
         ((short)(iVar6 % iVar8) + (short)DAT_BuildingDefinedData.field413_0xa04c[local_10][2]) *
         (sVar3 + 1);
    Random::RNG::nextRandomNumber2(&SEC_RNG);
    iVar8 = DAT_CurrentBuildingID;
    iVar9 = DAT_BuildingDefinedData.field413_0xa04c[local_10][0xc];
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field300_0x312 = 1;
    DAT_TribesState.tribes[_tribeID].tribeSubtype1 = (short)iVar9;
    DAT_BuildingsState.buildings[iVar8].field295_0x308 = 2000;
  }
  iVar8 = DAT_CurrentBuildingID;
  iVar6 = DAT_BuildingDefinedData.field413_0xa04c[local_10][0] -
          (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].incByFourUnk;
  iVar9 = DAT_BuildingDefinedData.field413_0xa04c[local_10][1];
  if (iVar6 < iVar9) {
    iVar6 = iVar9;
  }
  if (((DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) &&
      (DAT_GameSynchronyState.currentGameMode != GM_SKIRMISH_SINGLE_PLAYER)) && (iVar6 < 0x32)) {
    iVar6 = 0x32;
  }
  sVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].outpostRelatedUnk2;
  psVar12 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field295_0x308;
  *psVar12 = *psVar12 + 1;
  if (((sVar3 * -0xf + 100) * iVar6) / 100 <=
      (int)DAT_BuildingsState.buildings[iVar8].field295_0x308) {
    DAT_BuildingsState.buildings[iVar8].field295_0x308 = SEC_RNG.currentNumber2 % 0x28;
    Random::RNG::nextRandomNumber2(&SEC_RNG);
    sVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].outpostRelatedUnk3;
    if ((sVar3 < 1) ||
       ((int)DAT_TribesState.tribes[_tribeID].size <
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].outpostRelatedUnk05 + -1)) {
      uVar13 = (uint)(DAT_BuildingDefinedData.field413_0xa04c[local_10][4] != 0);
      if (DAT_BuildingDefinedData.field413_0xa04c[local_10][5] != 0) {
        uVar13 = uVar13 + 1;
      }
      if (DAT_BuildingDefinedData.field413_0xa04c[local_10][6] != 0) {
        uVar13 = uVar13 + 1;
      }
      if (DAT_BuildingDefinedData.field413_0xa04c[local_10][7] != 0) {
        uVar13 = uVar13 + 1;
      }
      if (DAT_BuildingDefinedData.field413_0xa04c[local_10][8] != 0) {
        uVar13 = uVar13 + 1;
      }
      if (DAT_BuildingDefinedData.field413_0xa04c[local_10][9] != 0) {
        uVar13 = uVar13 + 1;
      }
      if (DAT_BuildingDefinedData.field413_0xa04c[local_10][10] != 0) {
        uVar13 = uVar13 + 1;
      }
      if (DAT_BuildingDefinedData.field413_0xa04c[local_10][0xb] != 0) {
        uVar13 = uVar13 + 1;
      }
      if (((local_10 == 7) || (local_10 == 6)) &&
         (((sVar3 == 0 && (DAT_TribesState.tribes[_tribeID].size == 0)) ||
          ((DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field300_0x312 != 0 &&
           (0 < DAT_TribesState.tribes[_tribeID].size)))))) {
        uVar13 = 1;
      }
      UVar11 = DAT_BuildingDefinedData.field413_0xa04c[local_10]
               [(int)SEC_RNG.currentNumber2 % (int)uVar13 + 4];
      Random::RNG::nextRandomNumber2(&SEC_RNG);
      local_18 = (char *)0x1;
      if (((0 < DAT_BuildingsState.buildings[DAT_CurrentBuildingID].outpostRelatedUnk3) &&
          (DAT_TribesState.tribes[_tribeID].size == 0)) &&
         (DAT_GameState.playerDataArray[sVar2].aiType != AIT_NULL)) {
        local_18 = (char *)((int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].
                                 outpostRelatedUnk05 / 2);
        if (local_18 == (char *)0x0) {
          local_18 = (char *)0x1;
        }
        if (((local_10 == 7) || (local_10 == 6)) &&
           ((1 < (int)local_18 && (UVar11 == UT_S_CATAPULT)))) {
          UVar11 = DAT_BuildingDefinedData.field413_0xa04c[local_10][5];
        }
      }
      if (((DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) ||
          (DAT_GameSynchronyState.currentGameMode == GM_SKIRMISH_SINGLE_PLAYER)) ||
         (DAT_GameState.playerDataArray[sVar2].count_2 +
          DAT_GameState.playerDataArray[sVar2].armySize < DAT_GameState.mapAndTime.armySizeLimit)) {
        local_4 = 0;
        if (0 < (int)local_18) {
          do {
            iVar9 = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
            uVar13 = Map::Units::UnitsState::spawnUnit
                               (&DAT_UnitsState,iVar9,iVar9,
                                DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingEntryX *
                                8,DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingEntryY
                                  * 8,8,UVar11);
            if (uVar13 == 0) {
              return;
            }
            if (UVar11 == UT_S_CATAPULT) {
              DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field300_0x312 = 0;
            }
            Map::Units::TribesState::addUnitToTribe(&DAT_TribesState,uVar13,_tribeID);
            switch(UVar11) {
            case UT_S_CATAPULT:
            case UT_S_FBALLISTA:
              iVar9 = 2;
              break;
            case UT_S_TREBUCHET:
              iVar9 = 3;
              break;
            default:
              goto switchD_004121d2_caseD_29;
            case UT_S_TOWER:
            case UT_S_BATTERINGRAM:
              iVar9 = 4;
              break;
            case UT_S_SHIELD:
              iVar9 = 1;
            }
            do {
              iVar8 = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
                    /* spawn siege engineer */
              iVar8 = Map::Units::UnitsState::spawnUnit
                                (&DAT_UnitsState,iVar8,iVar8,
                                 DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingEntryX
                                 * 8,DAT_BuildingsState.buildings[DAT_CurrentBuildingID].
                                     buildingEntryY * 8,8,UT_E_ENGINEER);
              if (iVar8 != 0) {
                DAT_UnitsState.units[iVar8].targetingType = UIT_MAN_SIEGE_EQUIPMENT;
                DAT_UnitsState.units[iVar8].targetedUnitID__OR__engineerMannedSiegeEngineRef =
                     (short)uVar13;
              }
              iVar9 = iVar9 + -1;
            } while (iVar9 != 0);
switchD_004121d2_caseD_29:
            DAT_UnitsState.units[uVar13].aiUnitBehaviourType = 0x32;
            DAT_UnitsState.units[uVar13].goToRallyPoint = 0;
            local_4 = local_4 + 1;
          } while (local_4 < (int)local_18);
        }
        Map::Units::TribesState::giveTribeMoveInstruction
                  (&DAT_TribesState,_tribeID,
                   (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingEntryX,
                   (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingEntryY,0,0,
                   UMSE_0);
        if ((DAT_BuildingsState.buildings[DAT_CurrentBuildingID].outpostRelatedUnk05 <=
             DAT_TribesState.tribes[_tribeID].size) &&
           (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].outpostRelatedUnk3 < 1)) {
          AI::AICState::aiRegisterTribeAndAssignTarget
                    (&DAT_AICState,_tribeID,
                     DAT_BuildingsState.buildings[DAT_CurrentBuildingID].tribeUID);
          iVar9 = DAT_CurrentBuildingID;
          DAT_BuildingsState.buildings[DAT_CurrentBuildingID].tribeID = 0;
          psVar12 = &DAT_BuildingsState.buildings[iVar9].outpostRelatedUnk06;
          *psVar12 = *psVar12 + 100;
          psVar12 = &DAT_BuildingsState.buildings[iVar9].incByFourUnk;
          *psVar12 = *psVar12 + 4;
        }
      }
    }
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


// ================= _HoldStrong::Global::UpdateTunnelersGuild @ 00415bf0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateTunnelersGuild(void)

{
  int *piVar1;
  int iVar2;
  bool bVar3;
  
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar2 = DAT_CurrentBuildingID;
  bVar3 = DAT_GameSynchronyState.currentGameMode != GM_SOLITARY;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar2].animationIncrement = 1;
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


// ================= _HoldStrong::Global::UpdateOilSmelter @ 00415e80 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateOilSmelter(void)

{
  int *piVar1;
  byte bVar2;
  short sVar3;
  int iVar4;
  int iVar5;
  int iVar6;
  int iVar7;
  
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar5 = DAT_CurrentBuildingID;
  iVar6 = DAT_CurrentBuildingID * 0x32c;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].displayOwnerFlag = 1;
  DAT_BuildingsState.buildings[iVar5].field14_0x2c = 0;
  DAT_BuildingsState.buildings[iVar5].currentEmployeeCount = 0;
  piVar1 = &DAT_BuildingsState.buildings[iVar5].field28_0x58;
  *piVar1 = *piVar1 + 1;
  if (1 < DAT_BuildingsState.buildings[iVar5].field28_0x58) {
    DAT_BuildingsState.buildings[iVar5].field28_0x58 = 0;
  }
  DAT_BuildingsState.buildings[iVar5].buildingIsVisuallyActive = 1;
  sVar3 = DAT_BuildingsState.buildings[iVar5].state;
  if (sVar3 == 0) {
    DAT_BuildingsState.buildings[iVar5].animationIndex = 0;
    DAT_BuildingsState.buildings[iVar5].animationFrame = 0;
    DAT_BuildingsState.buildings[iVar5].state = 2;
  }
  else if (sVar3 == 1) {
    DAT_BuildingsState.buildings[iVar5].animationIndex = 0;
    DAT_BuildingsState.buildings[iVar5].animationFrame = 0;
  }
  else if (sVar3 == 2) {
    DAT_BuildingsState.buildings[iVar5].spriteOffetX = -0x10;
    DAT_BuildingsState.buildings[iVar5].spriteOffetY = -0x5c;
    DAT_BuildingsState.buildings[iVar5].animationFrame = 1;
    DAT_BuildingsState.buildings[iVar5].field66_0xbe = 0x1f;
    DAT_BuildingsState.buildings[iVar5].animationIndex = 0;
    DAT_BuildingsState.buildings[iVar5].state = 3;
  }
  else if (sVar3 == 3) {
    DAT_BuildingsState.buildings[iVar5].spriteOffetX = -0x10;
    DAT_BuildingsState.buildings[iVar5].spriteOffetY = -0x5c;
    if ((char)DAT_BuildingDefinedData.field148_0x73e0
              [DAT_BuildingsState.buildings[iVar5].animationIndex] < 1) {
      DAT_BuildingsState.buildings[iVar5].animationIndex = 0;
      DAT_BuildingsState.buildings[iVar5].state = 4;
    }
    else {
      DAT_BuildingsState.buildings[iVar5].animationFrame =
           (char)DAT_BuildingDefinedData.field148_0x73e0
                 [DAT_BuildingsState.buildings[iVar5].animationIndex] + 0x20;
    }
    sVar3 = DAT_BuildingsState.buildings[iVar5].field66_0xbe;
    if (sVar3 < 1) {
      DAT_BuildingsState.buildings[iVar5].animationIndex = 0;
      DAT_BuildingsState.buildings[iVar5].state = 4;
    }
    else {
LAB_004160fb:
      DAT_BuildingsState.buildings[iVar5].field66_0xbe = sVar3 + -1;
    }
  }
  else if (sVar3 == 4) {
    DAT_BuildingsState.buildings[iVar5].spriteOffetX = -0x10;
    DAT_BuildingsState.buildings[iVar5].spriteOffetY = -0x5c;
    if ((char)DAT_BuildingDefinedData.field149_0x7414
              [DAT_BuildingsState.buildings[iVar5].animationIndex] < 1) {
      DAT_BuildingsState.buildings[iVar5].animationIndex = 0;
      DAT_BuildingsState.buildings[iVar5].state = 5;
    }
    else {
      DAT_BuildingsState.buildings[iVar5].animationFrame =
           (char)DAT_BuildingDefinedData.field149_0x7414
                 [DAT_BuildingsState.buildings[iVar5].animationIndex] + 0x20;
    }
    if ((DAT_BuildingsState.buildings[iVar5].animationIndex == 0x1c) &&
       (DAT_BuildingsState.buildings[iVar5].animationActive != 0)) {
      DAT_BuildingsState.buildings[iVar5].field117_0x11a = 1;
      DAT_BuildingsState.buildings[iVar5].field25_0x4c = 0;
      piVar1 = &DAT_BuildingsState.buildings[iVar5].resourcePitch;
      *piVar1 = *piVar1 + 1;
    }
  }
  else if (sVar3 == 5) {
    DAT_BuildingsState.buildings[iVar5].spriteOffetX = -0x10;
    DAT_BuildingsState.buildings[iVar5].spriteOffetY = -0x5c;
    if ((char)DAT_BuildingDefinedData.field150_0x7464
              [DAT_BuildingsState.buildings[iVar5].animationIndex] < 1) {
LAB_0041622f:
      DAT_BuildingsState.buildings[iVar5].animationIndex = 0;
      DAT_BuildingsState.buildings[iVar5].field14_0x2c = 1;
      DAT_BuildingsState.buildings[iVar5].state = 1;
    }
    else {
      iVar4 = (char)DAT_BuildingDefinedData.field150_0x7464
                    [DAT_BuildingsState.buildings[iVar5].animationIndex] + 0x20;
LAB_00416072:
      DAT_BuildingsState.buildings[iVar5].animationFrame = iVar4;
    }
    sVar3 = DAT_BuildingsState.buildings[iVar5].field66_0xbe;
    if (sVar3 < 0x1f) {
      DAT_BuildingsState.buildings[iVar5].field66_0xbe = sVar3 + 1;
    }
    else {
      DAT_BuildingsState.buildings[iVar5].animationIndex = 0;
      DAT_BuildingsState.buildings[iVar5].field14_0x2c = 1;
      DAT_BuildingsState.buildings[iVar5].state = 1;
    }
  }
  else if (sVar3 == 6) {
    DAT_BuildingsState.buildings[iVar5].spriteOffetX = -0x48;
    DAT_BuildingsState.buildings[iVar5].spriteOffetY = -0x54;
    if ((char)DAT_BuildingDefinedData.field151_0x7494
              [DAT_BuildingsState.buildings[iVar5].animationIndex] < 1) {
      DAT_BuildingsState.buildings[iVar5].animationIndex = 0;
      DAT_BuildingsState.buildings[iVar5].state = 7;
    }
    else {
      DAT_BuildingsState.buildings[iVar5].animationFrame =
           (int)(char)DAT_BuildingDefinedData.field151_0x7494
                      [DAT_BuildingsState.buildings[iVar5].animationIndex];
    }
    sVar3 = DAT_BuildingsState.buildings[iVar5].field66_0xbe;
    if (0 < sVar3) goto LAB_004160fb;
    DAT_BuildingsState.buildings[iVar5].animationIndex = 0;
    DAT_BuildingsState.buildings[iVar5].state = 7;
  }
  else if (sVar3 == 7) {
    if ((DAT_BuildingsState.buildings[iVar5].animationActive != 0) &&
       (DAT_BuildingsState.buildings[iVar5].animationIndex == 10)) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar5].x,
                 (int)(short)DAT_BuildingsState.buildings[iVar5].y,FX_POT_OPEN);
    }
    if ((DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationActive != 0) &&
       (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex == 0xd)) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x,
                 (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,FX_OIL_REFILL);
    }
    iVar5 = DAT_CurrentBuildingID;
    iVar6 = DAT_CurrentBuildingID * 0x32c;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].spriteOffetX = -0x48;
    DAT_BuildingsState.buildings[iVar5].spriteOffetY = -0x54;
    if ((char)DAT_BuildingDefinedData.field152_0x74c4
              [DAT_BuildingsState.buildings[iVar5].animationIndex] < 1) {
      DAT_BuildingsState.buildings[iVar5].animationIndex = 0;
      DAT_BuildingsState.buildings[iVar5].state = 8;
      piVar1 = &DAT_BuildingsState.buildings[iVar5].resourcePitch;
      *piVar1 = *piVar1 + -1;
      iVar5 = (int)*(short *)&DAT_BuildingsState.buildings[iVar5].field_0x2a0;
      if (((iVar5 != 0) && (DAT_UnitsState.units[iVar5].unitType == UT_E_ENGINEER)) &&
         (DAT_UnitsState.units[iVar5].state.generic == (US_STAND_UPUnk|US_IDLEUnk))) {
        DAT_UnitsState.units[iVar5].resourceToDeposit = 1;
      }
    }
    else {
      DAT_BuildingsState.buildings[iVar5].animationFrame =
           (int)(char)DAT_BuildingDefinedData.field152_0x74c4
                      [DAT_BuildingsState.buildings[iVar5].animationIndex];
    }
  }
  else if (sVar3 == 8) {
    DAT_BuildingsState.buildings[iVar5].spriteOffetX = -0x48;
    DAT_BuildingsState.buildings[iVar5].spriteOffetY = -0x54;
    iVar4 = (int)(char)DAT_BuildingDefinedData.field153_0x74f4
                       [DAT_BuildingsState.buildings[iVar5].animationIndex];
    if (iVar4 < 1) goto LAB_0041622f;
    goto LAB_00416072;
  }
  iVar5 = *(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar6);
  if (*(int *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar6 + 0x1c)
      < 1) {
    bVar2 = DAT_BuildingDefinedData.field154_0x7524[iVar5];
  }
  else {
    bVar2 = DAT_BuildingDefinedData.field155_0x7554[iVar5];
  }
  *(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar6) = iVar5 + 1;
  if ((char)bVar2 < 1) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar6) = 0;
  }
  else {
    *(int *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar6) = (char)bVar2 + 0x3d;
  }
  if (*(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar6 + -6)
      == 1) {
    if (*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) == 1) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,
                 (int)*(short *)((int)DAT_BuildingsState.buildings[0].
                                      resourceArray_resourceTypePlus1 + iVar6 + -0x32),
                 (int)*(short *)((int)DAT_BuildingsState.buildings[0].
                                      resourceArray_resourceTypePlus1 + iVar6 + -0x30),
                 FX_POT_FLARE_UP);
    }
    iVar4 = DAT_CurrentBuildingID;
    iVar6 = DAT_CurrentBuildingID * 0x32c;
    iVar5 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field25_0x4c;
    bVar2 = DAT_BuildingDefinedData.field157_0x75ac[iVar5];
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field25_0x4c = iVar5 + 1;
    if ((char)bVar2 < 1) {
      DAT_BuildingsState.buildings[iVar4].field25_0x4c = 0;
      DAT_BuildingsState.buildings[iVar4].field117_0x11a = 0;
      goto LAB_004164bc;
    }
    iVar7 = (char)bVar2 + 0x7a;
  }
  else {
    iVar5 = *(int *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                    iVar6 + 0x1c);
    if (iVar5 < 1) {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field21_0x3c + iVar6) = 0;
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = 0;
      goto LAB_004164bc;
    }
    if (iVar5 < 2) {
      iVar5 = *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6);
      bVar2 = DAT_BuildingDefinedData.field156_0x7584[iVar5];
      *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = iVar5 + 1;
      if ((char)bVar2 < 1) {
        *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = 0;
        goto LAB_004164bc;
      }
      iVar7 = (char)bVar2 + 0x4d;
    }
    else if (iVar5 < 3) {
      iVar5 = *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6);
      bVar2 = DAT_BuildingDefinedData.field156_0x7584[iVar5];
      *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = iVar5 + 1;
      if ((char)bVar2 < 1) {
        *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = 0;
        goto LAB_004164bc;
      }
      iVar7 = (char)bVar2 + 0x52;
    }
    else if (iVar5 < 4) {
      iVar5 = *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6);
      bVar2 = DAT_BuildingDefinedData.field156_0x7584[iVar5];
      *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = iVar5 + 1;
      if ((char)bVar2 < 1) {
        *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = 0;
        goto LAB_004164bc;
      }
      iVar7 = (char)bVar2 + 0x57;
    }
    else if (iVar5 < 5) {
      iVar5 = *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6);
      bVar2 = DAT_BuildingDefinedData.field156_0x7584[iVar5];
      *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = iVar5 + 1;
      if ((char)bVar2 < 1) {
        *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = 0;
        goto LAB_004164bc;
      }
      iVar7 = (char)bVar2 + 0x5c;
    }
    else if (iVar5 < 6) {
      iVar5 = *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6);
      bVar2 = DAT_BuildingDefinedData.field156_0x7584[iVar5];
      *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = iVar5 + 1;
      if ((char)bVar2 < 1) {
        *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = 0;
        goto LAB_004164bc;
      }
      iVar7 = (char)bVar2 + 0x61;
    }
    else if (iVar5 < 7) {
      iVar5 = *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6);
      bVar2 = DAT_BuildingDefinedData.field156_0x7584[iVar5];
      *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = iVar5 + 1;
      if ((char)bVar2 < 1) {
        *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = 0;
        goto LAB_004164bc;
      }
      iVar7 = (char)bVar2 + 0x66;
    }
    else if (iVar5 < 8) {
      iVar5 = *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6);
      bVar2 = DAT_BuildingDefinedData.field156_0x7584[iVar5];
      *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = iVar5 + 1;
      if ((char)bVar2 < 1) {
        *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = 0;
        goto LAB_004164bc;
      }
      iVar7 = (char)bVar2 + 0x6b;
    }
    else {
      iVar4 = *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6);
      iVar7 = (int)(char)DAT_BuildingDefinedData.field156_0x7584[iVar4];
      if (iVar5 < 9) {
        *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = iVar4 + 1;
        if (iVar7 < 1) {
          *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = 0;
          goto LAB_004164bc;
        }
        iVar7 = iVar7 + 0x70;
      }
      else {
        *(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = iVar4 + 1;
        if (iVar7 < 1) {
          *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar6) = 0;
          goto LAB_004164bc;
        }
        iVar7 = iVar7 + 0x75;
      }
    }
  }
  *(int *)((int)&DAT_BuildingsState.buildings[0].field21_0x3c + iVar6) = iVar7;
LAB_004164bc:
  if (*(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                iVar6 + -0x52) == -1) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,DAT_CurrentBuildingID);
    iVar6 = DAT_CurrentBuildingID * 0x32c;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState = 0;
  }
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar6) = 1;
    piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar6);
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar6) / 2] < '\x01')
    {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar6) = 0;
    }
    *(int *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar6) =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar6) / 2];
    return;
  }
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar6) = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateStables @ 004174e0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateStables(void)

{
  short *psVar1;
  byte *pbVar2;
  int *piVar3;
  int buildingID;
  
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  Map::Buildings::BuildingsState::validateBuildingTetheredUnits(&DAT_BuildingsState,buildingID);
  if (((char)DAT_BuildingsState.buildings[buildingID].numberOfAnimals < '\x04') &&
     (psVar1 = &DAT_BuildingsState.buildings[buildingID].outpostRelatedUnk4, *psVar1 = *psVar1 + 1,
     0x226 < DAT_BuildingsState.buildings[buildingID].outpostRelatedUnk4)) {
    pbVar2 = &DAT_BuildingsState.buildings[buildingID].numberOfAnimals;
    *pbVar2 = *pbVar2 + 1;
    DAT_BuildingsState.buildings[buildingID].outpostRelatedUnk4 = 0;
    Game::GameStateStructures::recountStablesAndHorses(&DAT_GameState);
    buildingID = DAT_CurrentBuildingID;
  }
  DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 1;
  piVar3 = &DAT_BuildingsState.buildings[buildingID].field28_0x58;
  *piVar3 = *piVar3 + 1;
  if (5 < DAT_BuildingsState.buildings[buildingID].field28_0x58) {
    DAT_BuildingsState.buildings[buildingID].field28_0x58 = 0;
  }
  if (DAT_BuildingsState.buildings[buildingID].field28_0x58 < 1) {
    if ((char)DAT_BuildingsState.buildings[buildingID].numberOfAnimals < '\x01') {
      DAT_BuildingsState.buildings[buildingID].field20_0x38 = 0;
    }
    else if (DAT_BuildingsState.buildings[buildingID].randomOutpostField < '\x01') {
      piVar3 = &DAT_BuildingsState.buildings[buildingID].campgroundVclock;
      *piVar3 = *piVar3 + 1;
      if ((char)DAT_BuildingDefinedData.field147_0x715c
                [DAT_BuildingsState.buildings[buildingID].campgroundVclock] < '\x01') {
        DAT_BuildingsState.buildings[buildingID].campgroundVclock = 0;
      }
      DAT_BuildingsState.buildings[buildingID].field20_0x38 =
           (int)(char)DAT_BuildingDefinedData.field147_0x715c
                      [DAT_BuildingsState.buildings[buildingID].campgroundVclock];
    }
    else {
      DAT_BuildingsState.buildings[buildingID].field20_0x38 = 0x2a;
    }
    if ((char)DAT_BuildingsState.buildings[buildingID].numberOfAnimals < '\x02') {
      DAT_BuildingsState.buildings[buildingID].field21_0x3c = 0;
    }
    else if (DAT_BuildingsState.buildings[buildingID].randomOutpostField < '\x02') {
      piVar3 = &DAT_BuildingsState.buildings[buildingID].field25_0x4c;
      *piVar3 = *piVar3 + 1;
      if ((char)DAT_BuildingDefinedData.field147_0x715c
                [DAT_BuildingsState.buildings[buildingID].field25_0x4c] < '\x01') {
        DAT_BuildingsState.buildings[buildingID].field25_0x4c = 0;
      }
      DAT_BuildingsState.buildings[buildingID].field21_0x3c =
           (int)(char)DAT_BuildingDefinedData.field147_0x715c
                      [DAT_BuildingsState.buildings[buildingID].field25_0x4c];
    }
    else {
      DAT_BuildingsState.buildings[buildingID].field21_0x3c = 0x29;
    }
    if ((char)DAT_BuildingsState.buildings[buildingID].numberOfAnimals < '\x03') {
      DAT_BuildingsState.buildings[buildingID].field22_0x40 = 0;
    }
    else if (DAT_BuildingsState.buildings[buildingID].randomOutpostField < '\x03') {
      piVar3 = &DAT_BuildingsState.buildings[buildingID].field26_0x50;
      *piVar3 = *piVar3 + 1;
      if ((char)DAT_BuildingDefinedData.field147_0x715c
                [DAT_BuildingsState.buildings[buildingID].field26_0x50] < '\x01') {
        DAT_BuildingsState.buildings[buildingID].field26_0x50 = 0;
      }
      DAT_BuildingsState.buildings[buildingID].field22_0x40 =
           (int)(char)DAT_BuildingDefinedData.field147_0x715c
                      [DAT_BuildingsState.buildings[buildingID].field26_0x50];
    }
    else {
      DAT_BuildingsState.buildings[buildingID].field22_0x40 = 0x28;
    }
    if ((char)DAT_BuildingsState.buildings[buildingID].numberOfAnimals < '\x04') {
      DAT_BuildingsState.buildings[buildingID].field23_0x44 = 0;
    }
    else if (DAT_BuildingsState.buildings[buildingID].randomOutpostField < '\x04') {
      piVar3 = &DAT_BuildingsState.buildings[buildingID].field27_0x54;
      *piVar3 = *piVar3 + 1;
      if ((char)DAT_BuildingDefinedData.field147_0x715c
                [DAT_BuildingsState.buildings[buildingID].field27_0x54] < '\x01') {
        DAT_BuildingsState.buildings[buildingID].field27_0x54 = 0;
      }
      DAT_BuildingsState.buildings[buildingID].field23_0x44 =
           (int)(char)DAT_BuildingDefinedData.field147_0x715c
                      [DAT_BuildingsState.buildings[buildingID].field27_0x54];
    }
    else {
      DAT_BuildingsState.buildings[buildingID].field23_0x44 = 0x27;
    }
    if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
      DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 1;
      piVar3 = &DAT_BuildingsState.buildings[buildingID].ownerFlagFrame;
      *piVar3 = *piVar3 + 1;
      if ((char)DAT_BuildingDefinedData.field177_0x7e1c
                [DAT_BuildingsState.buildings[buildingID].ownerFlagFrame / 2] < '\x01') {
        DAT_BuildingsState.buildings[buildingID].ownerFlagFrame = 0;
      }
      DAT_BuildingsState.buildings[buildingID].field39_0x84 =
           (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                      [DAT_BuildingsState.buildings[buildingID].ownerFlagFrame / 2];
      return;
    }
    DAT_BuildingsState.buildings[buildingID].field39_0x84 = 0;
  }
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


// ================= _HoldStrong::Global::UpdateKeepManorHouse @ 004178e0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateKeepManorHouse(void)

{
  int *piVar1;
  short sVar2;
  short sVar3;
  int iVar4;
  byte bVar5;
  int iVar6;
  int iVar7;
  
  iVar6 = DAT_CurrentBuildingID;
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar6].currentHealth = DAT_BuildingsState.buildings[iVar6].maxHealth;
  DAT_BuildingsState.buildings[iVar6].someX = DAT_BuildingsState.buildings[iVar6].x + 3;
  bVar5 = (byte)DAT_GameCore.mapTimeInTicks & 3;
  DAT_BuildingsState.buildings[iVar6].someY = DAT_BuildingsState.buildings[iVar6].y + 9;
  if (((bVar5 == 0) && (DAT_GameCore.gameMode_2 != GM_EDITOR)) &&
     (DAT_GameCore.gameMode_2 != GM_SIEGE_THAT)) {
    iVar4 = DAT_GameState.playerDataArray[sVar2].startResources[0xf];
    if (0 < iVar4) {
      iVar7 = 1;
      if (iVar4 < 0x3e9) {
        if (100 < iVar4) {
          iVar7 = 10;
        }
      }
      else {
        iVar7 = 100;
      }
      piVar1 = DAT_GameState.playerDataArray[sVar2].currentResources + 0xf;
      *piVar1 = *piVar1 + iVar7;
      DAT_BuildingsState.buildings[iVar6].resourceRelatedCountDown = 100;
      sVar3 = (short)DAT_GameState.playerDataArray[sVar2].currentResources[0xf];
      DAT_GameState.playerDataArray[sVar2].startResources[0xf] = iVar4 - iVar7;
      DAT_GameState.playerDataArray[sVar2].beforeLastMonthsGold = sVar3;
      DAT_GameState.playerDataArray[sVar2].lastMonthsGold = sVar3;
      DAT_GameCore.countdown = 1;
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateKeepStoneKeep @ 004179b0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateKeepStoneKeep(void)

{
  int *piVar1;
  short sVar2;
  short sVar3;
  int iVar4;
  byte bVar5;
  int iVar6;
  int iVar7;
  
  iVar6 = DAT_CurrentBuildingID;
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar6].currentHealth = DAT_BuildingsState.buildings[iVar6].maxHealth;
  DAT_BuildingsState.buildings[iVar6].someX = DAT_BuildingsState.buildings[iVar6].x + 3;
  bVar5 = (byte)DAT_GameCore.mapTimeInTicks & 3;
  DAT_BuildingsState.buildings[iVar6].someY = DAT_BuildingsState.buildings[iVar6].y + 2;
  DAT_BuildingsState.buildings[iVar6].displayOwnerFlag = 1;
  DAT_BuildingsState.buildings[iVar6].field20_0x38 = 0x18;
  if (((bVar5 == 0) && (DAT_GameCore.gameMode_2 != GM_EDITOR)) &&
     (DAT_GameCore.gameMode_2 != GM_SIEGE_THAT)) {
    iVar4 = DAT_GameState.playerDataArray[sVar2].startResources[0xf];
    if (0 < iVar4) {
      iVar7 = 1;
      if (iVar4 < 0x3e9) {
        if (100 < iVar4) {
          iVar7 = 10;
        }
      }
      else {
        iVar7 = 100;
      }
      piVar1 = DAT_GameState.playerDataArray[sVar2].currentResources + 0xf;
      *piVar1 = *piVar1 + iVar7;
      DAT_BuildingsState.buildings[iVar6].resourceRelatedCountDown = 100;
      sVar3 = (short)DAT_GameState.playerDataArray[sVar2].currentResources[0xf];
      DAT_GameState.playerDataArray[sVar2].startResources[0xf] = iVar4 - iVar7;
      DAT_GameState.playerDataArray[sVar2].beforeLastMonthsGold = sVar3;
      DAT_GameState.playerDataArray[sVar2].lastMonthsGold = sVar3;
      DAT_GameCore.countdown = 1;
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateKeepStronghold @ 00417aa0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateKeepStronghold(void)

{
  int *piVar1;
  short sVar2;
  short sVar3;
  int iVar4;
  byte bVar5;
  int iVar6;
  int iVar7;
  
  iVar6 = DAT_CurrentBuildingID;
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar6].currentHealth = DAT_BuildingsState.buildings[iVar6].maxHealth;
  DAT_BuildingsState.buildings[iVar6].displayOwnerFlag = 1;
  DAT_BuildingsState.buildings[iVar6].field20_0x38 = 0x1b;
  DAT_BuildingsState.buildings[iVar6].someX = DAT_BuildingsState.buildings[iVar6].x + 5;
  bVar5 = (byte)DAT_GameCore.mapTimeInTicks & 3;
  DAT_BuildingsState.buildings[iVar6].someY = DAT_BuildingsState.buildings[iVar6].y + 4;
  if (((bVar5 == 0) && (DAT_GameCore.gameMode_2 != GM_EDITOR)) &&
     (DAT_GameCore.gameMode_2 != GM_SIEGE_THAT)) {
    iVar4 = DAT_GameState.playerDataArray[sVar2].startResources[0xf];
    if (0 < iVar4) {
      iVar7 = 1;
      if (iVar4 < 0x3e9) {
        if (100 < iVar4) {
          iVar7 = 10;
        }
      }
      else {
        iVar7 = 100;
      }
      piVar1 = DAT_GameState.playerDataArray[sVar2].currentResources + 0xf;
      *piVar1 = *piVar1 + iVar7;
      DAT_BuildingsState.buildings[iVar6].resourceRelatedCountDown = 100;
      sVar3 = (short)DAT_GameState.playerDataArray[sVar2].currentResources[0xf];
      DAT_GameState.playerDataArray[sVar2].startResources[0xf] = iVar4 - iVar7;
      DAT_GameState.playerDataArray[sVar2].beforeLastMonthsGold = sVar3;
      DAT_GameState.playerDataArray[sVar2].lastMonthsGold = sVar3;
      DAT_GameCore.countdown = 1;
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateDrawBridge @ 00417b90 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateDrawBridge(void)

{
  undefined2 *puVar1;
  byte bVar2;
  short sVar3;
  ushort uVar4;
  ushort uVar5;
  int iVar6;
  BOOLEnum BVar7;
  int iVar8;
  int iVar9;
  eSFX sfxOffsetInArray;
  
  iVar8 = DAT_CurrentBuildingID;
  sVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  iVar9 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingVariation -
          DAT_TileMapState.mapOrientation;
  if (iVar9 < 0) {
    iVar9 = iVar9 + 8;
  }
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].displayOwnerFlag = 0;
  DAT_BuildingsState.buildings[iVar8].field20_0x38 = 0;
  DAT_BuildingsState.buildings[iVar8].field21_0x3c = 0;
  DAT_BuildingsState.buildings[iVar8].field22_0x40 = 0;
  DAT_BuildingsState.buildings[iVar8].field23_0x44 = 0;
  DAT_BuildingsState.buildings[iVar8].animationIncrement = 1;
  bVar2 = DAT_BuildingsState.buildings[iVar8].drawBridgeState1;
  if (bVar2 == 0) {
    iVar6 = DAT_BuildingDefinedData.field414_0xa38c[iVar9 / 2];
    DAT_BuildingsState.buildings[iVar8].renderAnimation = 1;
    DAT_BuildingsState.buildings[iVar8].animationFrame = iVar6;
    if ((DAT_BuildingsState.buildings[iVar8].drawbridgeState2 == 10) &&
       (BVar7 = Map::TileMapState::isUnitBlockingSizeFiveFootprint(&DAT_TileMapState,iVar8),
       iVar8 = DAT_CurrentBuildingID, BVar7 == FALSE)) {
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].drawBridgeState1 = 1;
      DAT_BuildingsState.buildings[iVar8].animationIndex = 0;
      Map::TileMapState::floodMoatUnderRemovedBuilding(&DAT_TileMapState,iVar8);
      iVar8 = DAT_CurrentBuildingID;
      puVar1 = &DAT_GameState.playerDataArray[sVar3].someCount31;
      *puVar1 = *puVar1 + 1;
      DAT_BuildingsState.buildings[iVar8].drawbridgeState2 = 0xc;
    }
    DAT_BuildingsState.buildings[iVar8].displayOwnerFlag = 1;
    if (iVar9 == 0) {
      DAT_BuildingsState.buildings[iVar8].field20_0x38 = 0x4f;
      goto LAB_00417f35;
    }
    if (iVar9 == 2) {
      DAT_BuildingsState.buildings[iVar8].field21_0x3c = 0x50;
      goto LAB_00417f5a;
    }
    if (iVar9 == 4) {
      DAT_BuildingsState.buildings[iVar8].field22_0x40 = 0x4d;
      goto LAB_00417f7f;
    }
    if (iVar9 == 6) {
      DAT_BuildingsState.buildings[iVar8].field23_0x44 = 0x4e;
      goto LAB_00417fa4;
    }
  }
  else if (bVar2 == 2) {
    puVar1 = &DAT_GameState.playerDataArray[sVar3].someCount31;
    *puVar1 = *puVar1 + 1;
    iVar6 = DAT_BuildingDefinedData.field414_0xa38c[iVar9 / 2];
    DAT_BuildingsState.buildings[iVar8].renderAnimation = 1;
    DAT_BuildingsState.buildings[iVar8].animationFrame = iVar6 + 7;
    if (DAT_BuildingsState.buildings[iVar8].drawbridgeState2 == 0xb) {
      DAT_BuildingsState.buildings[iVar8].drawBridgeState1 = 3;
      DAT_BuildingsState.buildings[iVar8].animationIndex = 0;
      DAT_BuildingsState.buildings[iVar8].drawbridgeState2 = 0xc;
    }
  }
  else if (bVar2 == 1) {
    puVar1 = &DAT_GameState.playerDataArray[sVar3].someCount31;
    *puVar1 = *puVar1 + 1;
    DAT_BuildingsState.buildings[iVar8].renderAnimation = 1;
    if ((char)DAT_BuildingDefinedData.field139_0x6ae4
              [DAT_BuildingsState.buildings[iVar8].animationIndex] < '\x01') {
      DAT_BuildingsState.buildings[iVar8].drawBridgeState1 = 2;
      DAT_BuildingsState.buildings[iVar8].animationIndex = 0;
    }
    else {
      DAT_BuildingsState.buildings[iVar8].animationFrame =
           (int)(char)DAT_BuildingDefinedData.field139_0x6ae4
                      [DAT_BuildingsState.buildings[iVar8].animationIndex] +
           DAT_BuildingDefinedData.field414_0xa38c[iVar9 / 2];
      if ((DAT_BuildingsState.buildings[iVar8].animationIndex == 1) &&
         (DAT_BuildingsState.buildings[iVar8].animationActive != 0)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar8].x,
                   (int)(short)DAT_BuildingsState.buildings[iVar8].y,FX_DRAWBRIDGE_RAISING);
        iVar8 = DAT_CurrentBuildingID;
      }
      if ((DAT_BuildingsState.buildings[iVar8].animationIndex == 0x18) &&
         (DAT_BuildingsState.buildings[iVar8].animationActive != 0)) {
        uVar4 = DAT_BuildingsState.buildings[iVar8].y;
        uVar5 = DAT_BuildingsState.buildings[iVar8].x;
        sfxOffsetInArray = FX_DRAWBRIDGE_RAISED;
LAB_00417f21:
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)uVar5,(int)(short)uVar4,sfxOffsetInArray);
        iVar8 = DAT_CurrentBuildingID;
      }
    }
  }
  else if (bVar2 == 3) {
    puVar1 = &DAT_GameState.playerDataArray[sVar3].someCount31;
    *puVar1 = *puVar1 + 1;
    DAT_BuildingsState.buildings[iVar8].renderAnimation = 1;
    if ((char)DAT_BuildingDefinedData.field140_0x6b04
              [DAT_BuildingsState.buildings[iVar8].animationIndex] < '\x01') {
      DAT_BuildingsState.buildings[iVar8].animationIndex = 0;
      DAT_BuildingsState.buildings[iVar8].drawBridgeState1 = 0;
      Map::TileMapState::createWaterForDrawBridge(&DAT_TileMapState,iVar8);
      iVar8 = DAT_CurrentBuildingID;
    }
    else {
      DAT_BuildingsState.buildings[iVar8].animationFrame =
           (int)(char)DAT_BuildingDefinedData.field140_0x6b04
                      [DAT_BuildingsState.buildings[iVar8].animationIndex] +
           DAT_BuildingDefinedData.field414_0xa38c[iVar9 / 2];
      if ((DAT_BuildingsState.buildings[iVar8].animationIndex == 1) &&
         (DAT_BuildingsState.buildings[iVar8].animationActive != 0)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar8].x,
                   (int)(short)DAT_BuildingsState.buildings[iVar8].y,FX_DRAWBRIDGE_CONTROL);
        iVar8 = DAT_CurrentBuildingID;
      }
      if ((DAT_BuildingsState.buildings[iVar8].animationIndex == 5) &&
         (DAT_BuildingsState.buildings[iVar8].animationActive != 0)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar8].x,
                   (int)(short)DAT_BuildingsState.buildings[iVar8].y,FX_DRAWBRIDGE_LOWERING);
        iVar8 = DAT_CurrentBuildingID;
      }
      if ((DAT_BuildingsState.buildings[iVar8].animationIndex == 0x1c) &&
         (DAT_BuildingsState.buildings[iVar8].animationActive != 0)) {
        uVar4 = DAT_BuildingsState.buildings[iVar8].y;
        uVar5 = DAT_BuildingsState.buildings[iVar8].x;
        sfxOffsetInArray = FX_DRAWBRIDGE_LOWERED;
        goto LAB_00417f21;
      }
    }
  }
  if (iVar9 != 0) {
    if (iVar9 != 2) {
      if (iVar9 != 4) {
        if (iVar9 != 6) {
          return;
        }
LAB_00417fa4:
        DAT_BuildingsState.buildings[iVar8].spriteOffetX = -0x62;
        DAT_BuildingsState.buildings[iVar8].spriteOffetY = -0x9c;
        return;
      }
LAB_00417f7f:
      DAT_BuildingsState.buildings[iVar8].spriteOffetX = -0x65;
      DAT_BuildingsState.buildings[iVar8].spriteOffetY = -0x99;
      return;
    }
LAB_00417f5a:
    DAT_BuildingsState.buildings[iVar8].spriteOffetX = -0x57;
    DAT_BuildingsState.buildings[iVar8].spriteOffetY = -0x98;
    return;
  }
LAB_00417f35:
  DAT_BuildingsState.buildings[iVar8].spriteOffetX = -0x59;
  DAT_BuildingsState.buildings[iVar8].spriteOffetY = -0x9a;
  return;
}


// ================= _HoldStrong::Global::UpdateTower1 @ 00418c80 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateTower1(void)

{
  int iVar1;
  short sVar2;
  uint uVar3;
  int iVar4;
  int iVar5;
  uint uVar6;
  uint uVar7;
  uint uVar8;
  int local_20 [8];
  
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar1 = DAT_CurrentBuildingID;
  iVar4 = DAT_CurrentBuildingID * 0x32c;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 1;
  DAT_BuildingsState.buildings[iVar1].displayOwnerFlag = 1;
  DAT_BuildingsState.buildings[iVar1].animationFrame = 0;
  DAT_BuildingsState.buildings[iVar1].someX = DAT_BuildingsState.buildings[iVar1].x + 1;
  DAT_BuildingsState.buildings[iVar1].someY = DAT_BuildingsState.buildings[iVar1].y + 1;
  DAT_BuildingsState.buildings[iVar1].field20_0x38 = 0x7d;
  DAT_BuildingsState.buildings[iVar1].shouldRenderRoof = 0x7c;
  DAT_BuildingsState.buildings[iVar1].field21_0x3c = 0;
  DAT_BuildingsState.buildings[iVar1].field22_0x40 = 0;
  DAT_BuildingsState.buildings[iVar1].field23_0x44 = 0;
  DAT_BuildingsState.buildings[iVar1].field29_0x5c = 0;
  DAT_BuildingsState.buildings[iVar1].field33_0x6c = 0;
  DAT_BuildingsState.buildings[iVar1].field34_0x70 = 0;
  DAT_BuildingsState.buildings[iVar1].field35_0x74 = 0;
  DAT_BuildingsState.buildings[iVar1].field36_0x78 = 0;
  DAT_BuildingsState.buildings[iVar1].field37_0x7c = 0;
  DAT_BuildingsState.buildings[iVar1].ownerFlagFrame = 0;
  DAT_BuildingsState.buildings[iVar1].field39_0x84 = 0;
  local_20[1] = 0;
  local_20[2] = 0;
  local_20[3] = 0;
  local_20[4] = 0;
  local_20[5] = 0;
  local_20[6] = 0;
  local_20[7] = 0;
  DAT_BuildingsState.buildings[iVar1].field40_0x88 = 0;
  local_20[0] = 0;
  iVar5 = 9 - (DAT_BuildingsState.buildings[iVar1].currentHealth * 9) /
              (int)DAT_BuildingsState.buildings[iVar1].maxHealth;
  if (iVar5 < 9) {
    if (iVar5 == 0) goto LAB_00418e05;
  }
  else {
    iVar5 = 8;
  }
  if (0 < iVar5) {
    uVar8 = DAT_BuildingsState.buildings[iVar1].fireRelatedRNG1;
    uVar3 = (int)uVar8 >> 8;
    do {
      uVar6 = uVar8 & 0xf;
      uVar7 = uVar3 & 7;
      uVar8 = uVar8 + 1;
      uVar3 = uVar3 + 1;
      iVar5 = iVar5 + -1;
      local_20[uVar7] = uVar6 + 1;
    } while (iVar5 != 0);
  }
  DAT_BuildingsState.buildings[iVar1].field33_0x6c = local_20[0];
  DAT_BuildingsState.buildings[iVar1].field34_0x70 = local_20[1];
  DAT_BuildingsState.buildings[iVar1].field35_0x74 = local_20[2];
  DAT_BuildingsState.buildings[iVar1].field36_0x78 = local_20[3];
  DAT_BuildingsState.buildings[iVar1].field37_0x7c = local_20[4];
  DAT_BuildingsState.buildings[iVar1].ownerFlagFrame = local_20[5];
  DAT_BuildingsState.buildings[iVar1].field39_0x84 = local_20[6];
  DAT_BuildingsState.buildings[iVar1].field40_0x88 = local_20[7];
LAB_00418e05:
  sVar2 = DAT_BuildingsState.buildings[iVar1].field288_0x2fa;
  if ((0 < sVar2) &&
     (sVar2 = sVar2 + -1, DAT_BuildingsState.buildings[iVar1].field288_0x2fa = sVar2, sVar2 == 0)) {
    iVar5 = 0;
    sVar2 = 0;
    do {
      Map::TileMapState::getBuildingSizeIndexMappingData(iVar5,3);
      iVar1 = DAT_CurrentBuildingID;
      if (DAT_TileMapState.UnitLayer
          [DAT_ViewportRenderState.translationMatrix
           [(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y +
            DAT_TileMapState.buildingY].addXgetTile +
           (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x +
           DAT_TileMapState.buildingX] != 0) {
        sVar2 = 1;
        break;
      }
      iVar5 = iVar5 + 1;
    } while (iVar5 < DAT_TileMapState.constructionTileCount);
    iVar4 = DAT_CurrentBuildingID * 0x32c;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].hasUnitsOntop = sVar2;
    DAT_BuildingsState.buildings[iVar1].field288_0x2fa = 100;
  }
  if (*(short *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar4 + 0x2e) != 0) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].shouldRenderRoof + iVar4) = 0x7e;
  }
  return;
}


// ================= _HoldStrong::Global::UpdateKillingPit @ 0041e650 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateKillingPit(void)

{
  short *psVar1;
  int iVar2;
  int buildingID;
  
  buildingID = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[buildingID].animationIncrement = 1;
  if ((DAT_TileMapState.BuildingLayer
       [DAT_BuildingsState.buildings[buildingID].currentTilePositionAdjusted] == 0) ||
     ((short)DAT_TileMapState.BuildingLayer
             [DAT_BuildingsState.buildings[buildingID].currentTilePositionAdjusted] != buildingID))
  {
    DAT_TileMapState.showNoRubbleWhenDestroyingBuilding = 1;
    Map::Buildings::BuildingsState::destroyBuilding(&DAT_BuildingsState,buildingID);
    buildingID = DAT_CurrentBuildingID;
  }
  switch(DAT_BuildingsState.buildings[buildingID].state) {
  case 0:
    DAT_BuildingsState.buildings[buildingID].spriteID =
         (DAT_BuildingsState.buildings[buildingID].fireRelatedRNG1 & 7U) + 9;
    DAT_BuildingsState.buildings[buildingID].field117_0x11a = 0;
    DAT_BuildingsState.buildings[buildingID].animationIndex = 0;
    if ((short)DAT_BuildingsState.buildings[buildingID].killingPitField != 0) {
      return;
    }
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
    *(undefined2 *)&DAT_BuildingsState.buildings[DAT_CurrentBuildingID].killingPitField = 1;
    return;
  case 1:
    DAT_BuildingsState.buildings[buildingID].spriteID =
         (DAT_BuildingsState.buildings[buildingID].fireRelatedRNG1 & 7U) + 1;
    DAT_BuildingsState.buildings[buildingID].renderAnimation = 1;
    iVar2 = DAT_BuildingDefinedData.field418_0xa5a4
            [DAT_BuildingsState.buildings[buildingID].animationIndex];
    if (iVar2 == -1) {
      DAT_BuildingsState.buildings[buildingID].state = 2;
      DAT_BuildingsState.buildings[buildingID].field117_0x11a = 0;
      Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
      return;
    }
LAB_0041e704:
    DAT_BuildingsState.buildings[buildingID].animationFrame = iVar2;
    if (iVar2 != 0) {
      DAT_BuildingsState.buildings[buildingID].animationFrame =
           iVar2 + (DAT_BuildingsState.buildings[buildingID].fireRelatedRNG1 & 7U) * 4;
      Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
      return;
    }
    break;
  case 2:
    DAT_BuildingsState.buildings[buildingID].renderAnimation = 1;
    psVar1 = &DAT_BuildingsState.buildings[buildingID].field117_0x11a;
    *psVar1 = *psVar1 + 1;
    if (1999 < DAT_BuildingsState.buildings[buildingID].field117_0x11a) {
      DAT_TileMapState.showNoRubbleWhenDestroyingBuilding = 1;
      Map::Buildings::BuildingsState::destroyBuilding(&DAT_BuildingsState,buildingID);
      return;
    }
    break;
  case -2:
    DAT_BuildingsState.buildings[buildingID].spriteID =
         (DAT_BuildingsState.buildings[buildingID].fireRelatedRNG1 & 7U) + 1;
    DAT_BuildingsState.buildings[buildingID].renderAnimation = 1;
    iVar2 = DAT_BuildingDefinedData.field417_0xa53c
            [DAT_BuildingsState.buildings[buildingID].animationIndex];
    if (iVar2 != -1) goto LAB_0041e704;
    DAT_BuildingsState.buildings[buildingID].state = 0;
    break;
  case -1:
    DAT_BuildingsState.buildings[buildingID].spriteID =
         (DAT_BuildingsState.buildings[buildingID].fireRelatedRNG1 & 7U) + 1;
    DAT_BuildingsState.buildings[buildingID].state = -2;
    DAT_BuildingsState.buildings[buildingID].field117_0x11a = 0;
    DAT_BuildingsState.buildings[buildingID].animationIndex = 0;
    DAT_BuildingsState.buildings[buildingID].animationFrame =
         (DAT_BuildingsState.buildings[buildingID].fireRelatedRNG1 & 7U) * 4 + 4;
    DAT_BuildingsState.buildings[buildingID].renderAnimation = 1;
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
    return;
  default:
    goto switchD_0041e6bd_caseD_5;
  }
  Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
switchD_0041e6bd_caseD_5:
  return;
}


// ================= _HoldStrong::Global::UpdateTower2 @ 0041e870 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateTower2(void)

{
  int iVar1;
  uint uVar2;
  int *piVar3;
  uint uVar4;
  uint uVar5;
  int iVar6;
  int iVar7;
  uint uVar8;
  int local_20 [8];
  
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar6 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 1;
  DAT_BuildingsState.buildings[iVar6].displayOwnerFlag = 1;
  DAT_BuildingsState.buildings[iVar6].animationFrame = 0;
  DAT_BuildingsState.buildings[iVar6].someX = DAT_BuildingsState.buildings[iVar6].x + 1;
  DAT_BuildingsState.buildings[iVar6].someY = DAT_BuildingsState.buildings[iVar6].y + 1;
  DAT_BuildingsState.buildings[iVar6].field20_0x38 = 1;
  DAT_BuildingsState.buildings[iVar6].field21_0x3c = 0;
  DAT_BuildingsState.buildings[iVar6].field22_0x40 = 0;
  DAT_BuildingsState.buildings[iVar6].field23_0x44 = 0;
  DAT_BuildingsState.buildings[iVar6].field29_0x5c = 0;
  DAT_BuildingsState.buildings[iVar6].field33_0x6c = 0;
  DAT_BuildingsState.buildings[iVar6].field34_0x70 = 0;
  DAT_BuildingsState.buildings[iVar6].field35_0x74 = 0;
  DAT_BuildingsState.buildings[iVar6].field36_0x78 = 0;
  DAT_BuildingsState.buildings[iVar6].field37_0x7c = 0;
  DAT_BuildingsState.buildings[iVar6].ownerFlagFrame = 0;
  DAT_BuildingsState.buildings[iVar6].field39_0x84 = 0;
  DAT_BuildingsState.buildings[iVar6].field40_0x88 = 0;
  piVar3 = &DAT_BuildingsState.buildings[iVar6].buildingProgress;
  *piVar3 = *piVar3 + 1;
  if (0x27 < DAT_BuildingsState.buildings[iVar6].buildingProgress) {
    DAT_BuildingsState.buildings[iVar6].buildingProgress = 0;
    Map::Buildings::BuildingsState::computeBuildingEntranceFlagsForOrientations
              (&DAT_BuildingsState,iVar6);
  }
  iVar1 = Map::Buildings::BuildingsState::hasBuildingExitFlagForOrientation
                    (&DAT_BuildingsState,iVar6);
  if (iVar1 != 0) {
    DAT_BuildingsState.buildings[iVar6].field21_0x3c = 0x51;
    DAT_BuildingsState.buildings[iVar6].animationFrame = 1;
  }
  iVar1 = Map::Buildings::BuildingsState::hasBuildingEntranceFlagForOrientation
                    (&DAT_BuildingsState,iVar6);
  if (iVar1 != 0) {
    DAT_BuildingsState.buildings[iVar6].field23_0x44 = 0x5a;
    DAT_BuildingsState.buildings[iVar6].animationFrame = 1;
  }
  local_20[1] = 0;
  local_20[2] = 0;
  local_20[3] = 0;
  local_20[4] = 0;
  local_20[5] = 0;
  local_20[6] = 0;
  local_20[7] = 0;
  local_20[0] = 0;
  iVar1 = 9 - (DAT_BuildingsState.buildings[iVar6].currentHealth * 9) /
              (int)DAT_BuildingsState.buildings[iVar6].maxHealth;
  if (iVar1 < 9) {
    if (iVar1 == 0) goto LAB_0041ea51;
  }
  else {
    iVar1 = 8;
  }
  if (0 < iVar1) {
    uVar4 = DAT_BuildingsState.buildings[iVar6].fireRelatedRNG1;
    uVar2 = (int)uVar4 >> 8;
    do {
      uVar8 = uVar4 & 0xf;
      uVar5 = uVar2 & 7;
      uVar4 = uVar4 + 1;
      uVar2 = uVar2 + 1;
      iVar1 = iVar1 + -1;
      local_20[uVar5] = uVar8 + 1;
    } while (iVar1 != 0);
  }
  DAT_BuildingsState.buildings[iVar6].field33_0x6c = local_20[0];
  DAT_BuildingsState.buildings[iVar6].field34_0x70 = local_20[1];
  DAT_BuildingsState.buildings[iVar6].field35_0x74 = local_20[2];
  DAT_BuildingsState.buildings[iVar6].field36_0x78 = local_20[3];
  DAT_BuildingsState.buildings[iVar6].field37_0x7c = local_20[4];
  DAT_BuildingsState.buildings[iVar6].ownerFlagFrame = local_20[5];
  DAT_BuildingsState.buildings[iVar6].field39_0x84 = local_20[6];
  DAT_BuildingsState.buildings[iVar6].field40_0x88 = local_20[7];
LAB_0041ea51:
  if (DAT_BuildingsState.field34_0x18e074 != 0) {
    iVar6 = 0;
    do {
      Map::TileMapState::getBuildingSizeIndexMappingData(iVar6,4);
      iVar1 = DAT_ViewportRenderState.translationMatrix
              [(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y +
               DAT_TileMapState.buildingY].addXgetTile +
              (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x +
              DAT_TileMapState.buildingX;
      iVar7 = 0;
      DAT_TileMapState.MiscDisplayLayer[iVar1] = DAT_TileMapState.MiscDisplayLayer[iVar1] & 0xffef;
      piVar3 = DAT_BuildingDefinedData.field419_0xa73c + (DAT_TileMapState.mapOrientation / 2) * 4;
      do {
        if (*piVar3 == iVar6) {
          DAT_TileMapState.MiscDisplayLayer[iVar1] = DAT_TileMapState.MiscDisplayLayer[iVar1] | 0x10
          ;
          break;
        }
        iVar7 = iVar7 + 1;
        piVar3 = piVar3 + 1;
      } while (iVar7 < 4);
      iVar6 = iVar6 + 1;
    } while (iVar6 < DAT_TileMapState.constructionTileCount);
  }
  return;
}


// ================= _HoldStrong::Global::UpdateTower3 @ 0041eb00 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateTower3(void)

{
  int iVar1;
  uint uVar2;
  int *piVar3;
  uint uVar4;
  uint uVar5;
  int iVar6;
  int iVar7;
  uint uVar8;
  int local_20 [8];
  
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar6 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 1;
  DAT_BuildingsState.buildings[iVar6].displayOwnerFlag = 1;
  DAT_BuildingsState.buildings[iVar6].field20_0x38 = 4;
  DAT_BuildingsState.buildings[iVar6].field21_0x3c = 0;
  DAT_BuildingsState.buildings[iVar6].field22_0x40 = 0;
  DAT_BuildingsState.buildings[iVar6].field23_0x44 = 0;
  DAT_BuildingsState.buildings[iVar6].field29_0x5c = 0;
  DAT_BuildingsState.buildings[iVar6].animationFrame = 0;
  DAT_BuildingsState.buildings[iVar6].field33_0x6c = 0;
  DAT_BuildingsState.buildings[iVar6].field34_0x70 = 0;
  DAT_BuildingsState.buildings[iVar6].field35_0x74 = 0;
  DAT_BuildingsState.buildings[iVar6].field36_0x78 = 0;
  DAT_BuildingsState.buildings[iVar6].field37_0x7c = 0;
  DAT_BuildingsState.buildings[iVar6].ownerFlagFrame = 0;
  DAT_BuildingsState.buildings[iVar6].field39_0x84 = 0;
  DAT_BuildingsState.buildings[iVar6].field40_0x88 = 0;
  DAT_BuildingsState.buildings[iVar6].someX = DAT_BuildingsState.buildings[iVar6].x + 2;
  DAT_BuildingsState.buildings[iVar6].someY = DAT_BuildingsState.buildings[iVar6].y + 2;
  piVar3 = &DAT_BuildingsState.buildings[iVar6].buildingProgress;
  *piVar3 = *piVar3 + 1;
  if (0x27 < DAT_BuildingsState.buildings[iVar6].buildingProgress) {
    DAT_BuildingsState.buildings[iVar6].buildingProgress = 0;
    Map::Buildings::BuildingsState::computeBuildingEntranceFlagsForOrientations
              (&DAT_BuildingsState,iVar6);
  }
  iVar1 = Map::Buildings::BuildingsState::hasBuildingExitFlagForOrientation
                    (&DAT_BuildingsState,iVar6);
  if (iVar1 != 0) {
    DAT_BuildingsState.buildings[iVar6].field21_0x3c = 0x51;
    DAT_BuildingsState.buildings[iVar6].animationFrame = 1;
  }
  iVar1 = Map::Buildings::BuildingsState::hasBuildingEntranceFlagForOrientation
                    (&DAT_BuildingsState,iVar6);
  if (iVar1 != 0) {
    DAT_BuildingsState.buildings[iVar6].field23_0x44 = 0x5a;
    DAT_BuildingsState.buildings[iVar6].animationFrame = 1;
  }
  local_20[1] = 0;
  local_20[2] = 0;
  local_20[3] = 0;
  local_20[4] = 0;
  local_20[5] = 0;
  local_20[6] = 0;
  local_20[7] = 0;
  local_20[0] = 0;
  iVar1 = 9 - (DAT_BuildingsState.buildings[iVar6].currentHealth * 9) /
              (int)DAT_BuildingsState.buildings[iVar6].maxHealth;
  if (iVar1 < 9) {
    if (iVar1 == 0) goto LAB_0041ecf0;
  }
  else {
    iVar1 = 8;
  }
  if (0 < iVar1) {
    uVar4 = DAT_BuildingsState.buildings[iVar6].fireRelatedRNG1;
    uVar2 = (int)uVar4 >> 8;
    do {
      uVar8 = uVar4 & 0xf;
      uVar5 = uVar2 & 7;
      uVar4 = uVar4 + 1;
      uVar2 = uVar2 + 1;
      iVar1 = iVar1 + -1;
      local_20[uVar5] = uVar8 + 1;
    } while (iVar1 != 0);
  }
  DAT_BuildingsState.buildings[iVar6].field33_0x6c = local_20[0];
  DAT_BuildingsState.buildings[iVar6].field34_0x70 = local_20[1];
  DAT_BuildingsState.buildings[iVar6].field35_0x74 = local_20[2];
  DAT_BuildingsState.buildings[iVar6].field36_0x78 = local_20[3];
  DAT_BuildingsState.buildings[iVar6].field37_0x7c = local_20[4];
  DAT_BuildingsState.buildings[iVar6].ownerFlagFrame = local_20[5];
  DAT_BuildingsState.buildings[iVar6].field39_0x84 = local_20[6];
  DAT_BuildingsState.buildings[iVar6].field40_0x88 = local_20[7];
LAB_0041ecf0:
  if (DAT_BuildingsState.field34_0x18e074 != 0) {
    iVar6 = 0;
    do {
      Map::TileMapState::getBuildingSizeIndexMappingData(iVar6,5);
      iVar1 = DAT_ViewportRenderState.translationMatrix
              [(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y +
               DAT_TileMapState.buildingY].addXgetTile +
              (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x +
              DAT_TileMapState.buildingX;
      iVar7 = 0;
      DAT_TileMapState.MiscDisplayLayer[iVar1] = DAT_TileMapState.MiscDisplayLayer[iVar1] & 0xffef;
      piVar3 = DAT_BuildingDefinedData.field420_0xa77c + (DAT_TileMapState.mapOrientation / 2) * 6;
      do {
        if (*piVar3 == iVar6) {
          DAT_TileMapState.MiscDisplayLayer[iVar1] = DAT_TileMapState.MiscDisplayLayer[iVar1] | 0x10
          ;
          break;
        }
        iVar7 = iVar7 + 1;
        piVar3 = piVar3 + 1;
      } while (iVar7 < 6);
      iVar6 = iVar6 + 1;
    } while (iVar6 < DAT_TileMapState.constructionTileCount);
  }
  return;
}


// ================= _HoldStrong::Global::UpdateTower4 @ 0041eda0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateTower4(void)

{
  int iVar1;
  uint uVar2;
  int *piVar3;
  short sVar4;
  int iVar5;
  uint uVar6;
  uint uVar7;
  int iVar8;
  uint uVar9;
  int local_20 [8];
  
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar5 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 1;
  DAT_BuildingsState.buildings[iVar5].displayOwnerFlag = 1;
  DAT_BuildingsState.buildings[iVar5].field20_0x38 = 2;
  DAT_BuildingsState.buildings[iVar5].field21_0x3c = 0;
  DAT_BuildingsState.buildings[iVar5].field22_0x40 = 0;
  DAT_BuildingsState.buildings[iVar5].field23_0x44 = 0;
  DAT_BuildingsState.buildings[iVar5].field29_0x5c = 0;
  DAT_BuildingsState.buildings[iVar5].shouldRenderRoof = 0x7a;
  DAT_BuildingsState.buildings[iVar5].shouldRenderSomeOverlay = 0;
  DAT_BuildingsState.buildings[iVar5].animationFrame = 0;
  DAT_BuildingsState.buildings[iVar5].field33_0x6c = 0;
  DAT_BuildingsState.buildings[iVar5].field34_0x70 = 0;
  DAT_BuildingsState.buildings[iVar5].field35_0x74 = 0;
  DAT_BuildingsState.buildings[iVar5].field36_0x78 = 0;
  DAT_BuildingsState.buildings[iVar5].field37_0x7c = 0;
  DAT_BuildingsState.buildings[iVar5].ownerFlagFrame = 0;
  DAT_BuildingsState.buildings[iVar5].field39_0x84 = 0;
  DAT_BuildingsState.buildings[iVar5].field40_0x88 = 0;
  DAT_BuildingsState.buildings[iVar5].someX = DAT_BuildingsState.buildings[iVar5].x + 2;
  DAT_BuildingsState.buildings[iVar5].someY = DAT_BuildingsState.buildings[iVar5].y + 2;
  piVar3 = &DAT_BuildingsState.buildings[iVar5].buildingProgress;
  *piVar3 = *piVar3 + 1;
  if (0x27 < DAT_BuildingsState.buildings[iVar5].buildingProgress) {
    DAT_BuildingsState.buildings[iVar5].buildingProgress = 0;
    Map::Buildings::BuildingsState::computeBuildingEntranceFlagsForOrientations
              (&DAT_BuildingsState,iVar5);
  }
  iVar1 = Map::Buildings::BuildingsState::hasBuildingExitFlagForOrientation
                    (&DAT_BuildingsState,iVar5);
  if (iVar1 != 0) {
    DAT_BuildingsState.buildings[iVar5].field21_0x3c = 0x51;
    DAT_BuildingsState.buildings[iVar5].animationFrame = 1;
  }
  iVar1 = Map::Buildings::BuildingsState::hasBuildingEntranceFlagForOrientation
                    (&DAT_BuildingsState,iVar5);
  if (iVar1 != 0) {
    DAT_BuildingsState.buildings[iVar5].field23_0x44 = 0x5a;
    DAT_BuildingsState.buildings[iVar5].animationFrame = 1;
  }
  local_20[1] = 0;
  local_20[2] = 0;
  local_20[3] = 0;
  local_20[4] = 0;
  local_20[5] = 0;
  local_20[6] = 0;
  local_20[7] = 0;
  local_20[0] = 0;
  iVar1 = 9 - (DAT_BuildingsState.buildings[iVar5].currentHealth * 9) /
              (int)DAT_BuildingsState.buildings[iVar5].maxHealth;
  if (iVar1 < 9) {
    if (iVar1 == 0) goto LAB_0041efa6;
  }
  else {
    iVar1 = 8;
  }
  iVar8 = iVar5;
  if (0 < iVar1) {
    uVar6 = DAT_BuildingsState.buildings[iVar5].fireRelatedRNG1;
    uVar2 = (int)uVar6 >> 8;
    do {
      uVar7 = uVar6 & 0xf;
      uVar9 = uVar2 & 7;
      uVar6 = uVar6 + 1;
      uVar2 = uVar2 + 1;
      iVar1 = iVar1 + -1;
      local_20[uVar9] = uVar7 + 1;
      iVar8 = DAT_CurrentBuildingID;
    } while (iVar1 != 0);
  }
  DAT_BuildingsState.buildings[iVar5].field33_0x6c = local_20[0];
  DAT_BuildingsState.buildings[iVar5].field34_0x70 = local_20[1];
  DAT_BuildingsState.buildings[iVar5].field35_0x74 = local_20[2];
  DAT_BuildingsState.buildings[iVar5].field36_0x78 = local_20[3];
  DAT_BuildingsState.buildings[iVar5].field37_0x7c = local_20[4];
  DAT_BuildingsState.buildings[iVar5].ownerFlagFrame = local_20[5];
  DAT_BuildingsState.buildings[iVar5].field39_0x84 = local_20[6];
  DAT_BuildingsState.buildings[iVar5].field40_0x88 = local_20[7];
  iVar5 = iVar8;
LAB_0041efa6:
  iVar1 = 0;
  if (DAT_BuildingsState.field34_0x18e074 != 0) {
    do {
      Map::TileMapState::getBuildingSizeIndexMappingData(iVar1,6);
      iVar5 = DAT_ViewportRenderState.translationMatrix
              [(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y +
               DAT_TileMapState.buildingY].addXgetTile +
              (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x +
              DAT_TileMapState.buildingX;
      iVar8 = 0;
      DAT_TileMapState.MiscDisplayLayer[iVar5] = DAT_TileMapState.MiscDisplayLayer[iVar5] & 0xffef;
      piVar3 = DAT_BuildingDefinedData.field421_0xa7dc + (DAT_TileMapState.mapOrientation / 2) * 8;
      do {
        if (*piVar3 == iVar1) {
          DAT_TileMapState.MiscDisplayLayer[iVar5] = DAT_TileMapState.MiscDisplayLayer[iVar5] | 0x10
          ;
          break;
        }
        iVar8 = iVar8 + 1;
        piVar3 = piVar3 + 1;
      } while (iVar8 < 8);
      iVar1 = iVar1 + 1;
      iVar5 = DAT_CurrentBuildingID;
    } while (iVar1 < DAT_TileMapState.constructionTileCount);
  }
  iVar1 = iVar5 * 0x32c;
  sVar4 = DAT_BuildingsState.buildings[iVar5].field288_0x2fa;
  if ((0 < sVar4) &&
     (sVar4 = sVar4 + -1, DAT_BuildingsState.buildings[iVar5].field288_0x2fa = sVar4, sVar4 == 0)) {
    iVar5 = 0;
    sVar4 = 0;
    do {
      Map::TileMapState::getBuildingSizeIndexMappingData(iVar5,6);
      iVar8 = DAT_CurrentBuildingID;
      if (DAT_TileMapState.UnitLayer
          [DAT_ViewportRenderState.translationMatrix
           [(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y +
            DAT_TileMapState.buildingY].addXgetTile +
           (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x +
           DAT_TileMapState.buildingX] != 0) {
        sVar4 = 1;
        break;
      }
      iVar5 = iVar5 + 1;
    } while (iVar5 < DAT_TileMapState.constructionTileCount);
    iVar1 = DAT_CurrentBuildingID * 0x32c;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].hasUnitsOntop = sVar4;
    DAT_BuildingsState.buildings[iVar8].field288_0x2fa = 100;
  }
  if (*(short *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar1 + 0x2e) != 0) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].shouldRenderSomeOverlay + iVar1) = 0x7b;
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].shouldRenderRoof + iVar1) = 0;
  }
  return;
}


// ================= _HoldStrong::Global::UpdateTower5 @ 0041f110 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateTower5(void)

{
  int iVar1;
  uint uVar2;
  int *piVar3;
  uint uVar4;
  uint uVar5;
  int iVar6;
  int iVar7;
  uint uVar8;
  int local_20 [8];
  
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar6 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 1;
  DAT_BuildingsState.buildings[iVar6].displayOwnerFlag = 1;
  DAT_BuildingsState.buildings[iVar6].field20_0x38 = 3;
  DAT_BuildingsState.buildings[iVar6].field21_0x3c = 0;
  DAT_BuildingsState.buildings[iVar6].field22_0x40 = 0;
  DAT_BuildingsState.buildings[iVar6].field23_0x44 = 0;
  DAT_BuildingsState.buildings[iVar6].field29_0x5c = 0;
  DAT_BuildingsState.buildings[iVar6].animationFrame = 0;
  DAT_BuildingsState.buildings[iVar6].field33_0x6c = 0;
  DAT_BuildingsState.buildings[iVar6].field34_0x70 = 0;
  DAT_BuildingsState.buildings[iVar6].field35_0x74 = 0;
  DAT_BuildingsState.buildings[iVar6].field36_0x78 = 0;
  DAT_BuildingsState.buildings[iVar6].field37_0x7c = 0;
  DAT_BuildingsState.buildings[iVar6].ownerFlagFrame = 0;
  DAT_BuildingsState.buildings[iVar6].field39_0x84 = 0;
  DAT_BuildingsState.buildings[iVar6].field40_0x88 = 0;
  DAT_BuildingsState.buildings[iVar6].someX = DAT_BuildingsState.buildings[iVar6].x + 2;
  DAT_BuildingsState.buildings[iVar6].someY = DAT_BuildingsState.buildings[iVar6].y + 2;
  piVar3 = &DAT_BuildingsState.buildings[iVar6].buildingProgress;
  *piVar3 = *piVar3 + 1;
  if (0x27 < DAT_BuildingsState.buildings[iVar6].buildingProgress) {
    DAT_BuildingsState.buildings[iVar6].buildingProgress = 0;
    Map::Buildings::BuildingsState::computeBuildingEntranceFlagsForOrientations
              (&DAT_BuildingsState,iVar6);
  }
  iVar1 = Map::Buildings::BuildingsState::hasBuildingExitFlagForOrientation
                    (&DAT_BuildingsState,iVar6);
  if (iVar1 != 0) {
    DAT_BuildingsState.buildings[iVar6].field21_0x3c = 0x51;
    DAT_BuildingsState.buildings[iVar6].animationFrame = 1;
  }
  iVar1 = Map::Buildings::BuildingsState::hasBuildingEntranceFlagForOrientation
                    (&DAT_BuildingsState,iVar6);
  if (iVar1 != 0) {
    DAT_BuildingsState.buildings[iVar6].field23_0x44 = 0x5a;
    DAT_BuildingsState.buildings[iVar6].animationFrame = 1;
  }
  local_20[1] = 0;
  local_20[2] = 0;
  local_20[3] = 0;
  local_20[4] = 0;
  local_20[5] = 0;
  local_20[6] = 0;
  local_20[7] = 0;
  local_20[0] = 0;
  iVar1 = 9 - (DAT_BuildingsState.buildings[iVar6].currentHealth * 9) /
              (int)DAT_BuildingsState.buildings[iVar6].maxHealth;
  if (iVar1 < 9) {
    if (iVar1 == 0) goto LAB_0041f300;
  }
  else {
    iVar1 = 8;
  }
  if (0 < iVar1) {
    uVar4 = DAT_BuildingsState.buildings[iVar6].fireRelatedRNG1;
    uVar2 = (int)uVar4 >> 8;
    do {
      uVar8 = uVar4 & 0xf;
      uVar5 = uVar2 & 7;
      uVar4 = uVar4 + 1;
      uVar2 = uVar2 + 1;
      iVar1 = iVar1 + -1;
      local_20[uVar5] = uVar8 + 1;
    } while (iVar1 != 0);
  }
  DAT_BuildingsState.buildings[iVar6].field33_0x6c = local_20[0];
  DAT_BuildingsState.buildings[iVar6].field34_0x70 = local_20[1];
  DAT_BuildingsState.buildings[iVar6].field35_0x74 = local_20[2];
  DAT_BuildingsState.buildings[iVar6].field36_0x78 = local_20[3];
  DAT_BuildingsState.buildings[iVar6].field37_0x7c = local_20[4];
  DAT_BuildingsState.buildings[iVar6].ownerFlagFrame = local_20[5];
  DAT_BuildingsState.buildings[iVar6].field39_0x84 = local_20[6];
  DAT_BuildingsState.buildings[iVar6].field40_0x88 = local_20[7];
LAB_0041f300:
  if (DAT_BuildingsState.field34_0x18e074 != 0) {
    iVar6 = 0;
    do {
      Map::TileMapState::getBuildingSizeIndexMappingData(iVar6,6);
      iVar1 = DAT_ViewportRenderState.translationMatrix
              [(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y +
               DAT_TileMapState.buildingY].addXgetTile +
              (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x +
              DAT_TileMapState.buildingX;
      iVar7 = 0;
      DAT_TileMapState.MiscDisplayLayer[iVar1] = DAT_TileMapState.MiscDisplayLayer[iVar1] & 0xffef;
      piVar3 = DAT_BuildingDefinedData.field421_0xa7dc + (DAT_TileMapState.mapOrientation / 2) * 8;
      do {
        if (*piVar3 == iVar6) {
          DAT_TileMapState.MiscDisplayLayer[iVar1] = DAT_TileMapState.MiscDisplayLayer[iVar1] | 0x10
          ;
          break;
        }
        iVar7 = iVar7 + 1;
        piVar3 = piVar3 + 1;
      } while (iVar7 < 8);
      iVar6 = iVar6 + 1;
    } while (iVar6 < DAT_TileMapState.constructionTileCount);
  }
  return;
}


// ================= _HoldStrong::Global::UpdateDogCage @ 00420a30 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateDogCage(void)

{
  short *psVar1;
  byte bVar2;
  int buildingID;
  int iVar3;
  int iVar4;
  int iVar5;
  
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  psVar1 = &DAT_GameState.playerDataArray[DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner]
            .dogCageCount;
  *psVar1 = *psVar1 + 1;
  iVar3 = (int)DAT_BuildingsState.buildings[buildingID].insideUnitID1;
  iVar4 = 0;
  iVar5 = 0;
  if ((iVar3 != 0) &&
     (DAT_BuildingsState.buildings[buildingID].insideUnitUID1 == DAT_UnitsState.units[iVar3].uid)) {
    iVar5 = 1;
    if (DAT_UnitsState.units[iVar3].state.generic == 0xd2) {
      iVar4 = 1;
      iVar5 = 1;
    }
  }
  iVar3 = (int)DAT_BuildingsState.buildings[buildingID].insideUnitID2;
  if (((iVar3 != 0) &&
      (DAT_BuildingsState.buildings[buildingID].insideUnitUID2 == DAT_UnitsState.units[iVar3].uid))
     && (iVar5 = iVar5 + 1, DAT_UnitsState.units[iVar3].state.generic == 0xd2)) {
    iVar4 = iVar4 + 1;
  }
  iVar3 = (int)DAT_BuildingsState.buildings[buildingID].insideUnitID3;
  if (((iVar3 != 0) &&
      (DAT_BuildingsState.buildings[buildingID].insideUnitUID3 == DAT_UnitsState.units[iVar3].uid))
     && (iVar5 = iVar5 + 1, DAT_UnitsState.units[iVar3].state.generic == 0xd2)) {
    iVar4 = iVar4 + 1;
  }
  iVar3 = (int)DAT_BuildingsState.buildings[buildingID].insideUnitID4;
  if (((iVar3 != 0) &&
      (DAT_BuildingsState.buildings[buildingID].insideUnitUID4 == DAT_UnitsState.units[iVar3].uid))
     && (iVar5 = iVar5 + 1, DAT_UnitsState.units[iVar3].state.generic == 0xd2)) {
    iVar4 = iVar4 + 1;
  }
  if (iVar5 == 0) {
    DAT_BuildingsState.buildings[buildingID].renderAnimation = 0;
    DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 0;
    DAT_TileMapState.showNoRubbleWhenDestroyingBuilding = 1;
    Map::Buildings::BuildingsState::destroyBuilding(&DAT_BuildingsState,buildingID);
  }
  else {
    if (iVar4 == 0) {
      DAT_BuildingsState.buildings[buildingID].renderAnimation = 0;
      DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 0;
      return;
    }
    DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 0;
    DAT_BuildingsState.buildings[buildingID].field66_0xbe = 0;
    Map::Buildings::BuildingsState::updateBuildingSignpostCounter(&DAT_BuildingsState,buildingID,1);
    DAT_BuildingsState.buildings[buildingID].renderAnimation = 1;
    bVar2 = DAT_BuildingDefinedData.field166_0x794c
            [DAT_BuildingsState.buildings[buildingID].animationIndex];
    DAT_BuildingsState.buildings[buildingID].animationFrame = (int)(char)bVar2;
    if ((char)bVar2 < 1) {
      DAT_BuildingsState.buildings[buildingID].animationIndex = 0;
      DAT_BuildingsState.buildings[buildingID].animationFrame = 1;
      return;
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateGateHouseLarge @ 004238b0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateGateHouseLarge(void)

{
  byte bVar1;
  int iVar2;
  uint uVar3;
  int iVar4;
  uint uVar5;
  uint uVar6;
  uint uVar7;
  int local_14;
  int local_10 [4];
  
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  local_14 = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingVariation;
  Map::Buildings::BuildingsState::updateGateDrawBridgeOpenCloseLogic(&DAT_BuildingsState);
  iVar2 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].someX =
       DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x + 4;
  DAT_BuildingsState.buildings[iVar2].someY = DAT_BuildingsState.buildings[iVar2].y + 2;
  if ((DAT_TileMapState.mapOrientation == 2) || (DAT_TileMapState.mapOrientation == 6)) {
    local_14 = local_14 + 1;
  }
  if (0x51 < local_14) {
    local_14 = 0x50;
  }
  DAT_BuildingsState.buildings[iVar2].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar2].displayOwnerFlag = 1;
  DAT_BuildingsState.buildings[iVar2].field20_0x38 = 0;
  DAT_BuildingsState.buildings[iVar2].field21_0x3c = 0;
  if (local_14 == 0x50) {
    DAT_BuildingsState.buildings[iVar2].field20_0x38 = 0x2c;
  }
  else {
    DAT_BuildingsState.buildings[iVar2].field21_0x3c = 0x2d;
  }
  DAT_BuildingsState.buildings[iVar2].field22_0x40 = 0;
  DAT_BuildingsState.buildings[iVar2].field23_0x44 = 0;
  if (local_14 == 0x50) {
    DAT_BuildingsState.buildings[iVar2].field22_0x40 = 0xd;
  }
  else {
    DAT_BuildingsState.buildings[iVar2].field23_0x44 = 0xe;
  }
  DAT_BuildingsState.buildings[iVar2].field33_0x6c = 0;
  DAT_BuildingsState.buildings[iVar2].field34_0x70 = 0;
  DAT_BuildingsState.buildings[iVar2].field35_0x74 = 0;
  DAT_BuildingsState.buildings[iVar2].field36_0x78 = 0;
  DAT_BuildingsState.buildings[iVar2].field37_0x7c = 0;
  DAT_BuildingsState.buildings[iVar2].ownerFlagFrame = 0;
  DAT_BuildingsState.buildings[iVar2].field39_0x84 = 0;
  local_10[1] = 0;
  DAT_BuildingsState.buildings[iVar2].field40_0x88 = 0;
  local_10[0] = 0;
  local_10[2] = 0;
  local_10[3] = 0;
  iVar4 = 5 - (DAT_BuildingsState.buildings[iVar2].currentHealth * 5) /
              (int)DAT_BuildingsState.buildings[iVar2].maxHealth;
  if (iVar4 < 5) {
    if (iVar4 == 0) goto LAB_00423a8d;
  }
  else {
    iVar4 = 4;
  }
  if (0 < iVar4) {
    uVar6 = DAT_BuildingsState.buildings[iVar2].fireRelatedRNG1;
    uVar3 = (int)uVar6 >> 8;
    do {
      uVar7 = uVar6 & 0xf;
      uVar5 = uVar3 & 3;
      uVar6 = uVar6 + 1;
      uVar3 = uVar3 + 1;
      iVar4 = iVar4 + -1;
      local_10[uVar5] = uVar7 + 1;
    } while (iVar4 != 0);
  }
  if (local_14 == 0x50) {
    DAT_BuildingsState.buildings[iVar2].field33_0x6c = local_10[0];
    DAT_BuildingsState.buildings[iVar2].field34_0x70 = local_10[1];
    DAT_BuildingsState.buildings[iVar2].field35_0x74 = local_10[2];
    DAT_BuildingsState.buildings[iVar2].field36_0x78 = local_10[3];
  }
  else {
    DAT_BuildingsState.buildings[iVar2].field37_0x7c = local_10[0];
    DAT_BuildingsState.buildings[iVar2].ownerFlagFrame = local_10[1];
    DAT_BuildingsState.buildings[iVar2].field39_0x84 = local_10[2];
    DAT_BuildingsState.buildings[iVar2].field40_0x88 = local_10[3];
  }
LAB_00423a8d:
  DAT_BuildingsState.buildings[iVar2].field29_0x5c = 0;
  DAT_BuildingsState.buildings[iVar2].shouldRenderRoof = 0;
  DAT_BuildingsState.buildings[iVar2].animationIncrement = 1;
  DAT_BuildingsState.buildings[iVar2].renderAnimation = 1;
  bVar1 = DAT_BuildingsState.buildings[iVar2].pathLinkageRelated2;
  if (bVar1 == 0) {
    if (DAT_BuildingsState.buildings[iVar2].gateState == 10) {
      DAT_BuildingsState.buildings[iVar2].pathLinkageRelated2 = 1;
      DAT_BuildingsState.buildings[iVar2].gateState = 0xc;
      DAT_BuildingsState.buildings[iVar2].animationIndex = 0;
      return;
    }
  }
  else {
    if (bVar1 == 2) {
      if (DAT_BuildingsState.buildings[iVar2].gateState == 0xb) {
        DAT_BuildingsState.buildings[iVar2].pathLinkageRelated2 = 3;
        DAT_BuildingsState.buildings[iVar2].gateState = 0xc;
        DAT_BuildingsState.buildings[iVar2].animationIndex = 0;
      }
      if (local_14 != 0x50) {
        DAT_BuildingsState.buildings[iVar2].shouldRenderRoof = 6;
        return;
      }
      DAT_BuildingsState.buildings[iVar2].field29_0x5c = 0xc;
      return;
    }
    if (bVar1 == 1) {
      if (DAT_BuildingsState.buildings[iVar2].animationActive != 0) {
        if (DAT_BuildingsState.buildings[iVar2].animationIndex == 1) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar2].x,
                     (int)(short)DAT_BuildingsState.buildings[iVar2].y,FX_PC_DROP);
        }
        if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex == 0x14) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x
                     ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,FX_PC_SLAM);
        }
      }
      iVar2 = DAT_CurrentBuildingID;
      bVar1 = DAT_BuildingDefinedData.field142_0x6b44
              [DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex];
      if ('\0' < (char)bVar1) {
        if (local_14 != 0x50) {
          DAT_BuildingsState.buildings[DAT_CurrentBuildingID].shouldRenderRoof = (int)(char)bVar1;
          return;
        }
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field29_0x5c = (char)bVar1 + 6;
        return;
      }
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].pathLinkageRelated2 = 2;
      Map::Navigation::PathFindingState::updatePathLinkageTileMapRelatedToGates(iVar2);
      if (local_14 != 0x50) {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].shouldRenderRoof = 6;
        return;
      }
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field29_0x5c = 0xc;
      return;
    }
    if (bVar1 == 3) {
      if ((DAT_BuildingsState.buildings[iVar2].animationActive != 0) &&
         (DAT_BuildingsState.buildings[iVar2].animationIndex == 1)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar2].x,
                   (int)(short)DAT_BuildingsState.buildings[iVar2].y,FX_PC_LIFT);
      }
      iVar2 = DAT_CurrentBuildingID;
      bVar1 = DAT_BuildingDefinedData.field141_0x6b28
              [DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex];
      if ((char)bVar1 < '\x01') {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].pathLinkageRelated2 = 0;
        Map::Navigation::PathFindingState::updatePathLinkageTileMapRelatedToGates(iVar2);
        return;
      }
      if (local_14 == 0x50) {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field29_0x5c = (char)bVar1 + 6;
        return;
      }
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].shouldRenderRoof = (int)(char)bVar1;
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateGateHouseSmall @ 00423cd0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateGateHouseSmall(void)

{
  byte bVar1;
  int iVar2;
  uint uVar3;
  int iVar4;
  uint uVar5;
  uint uVar6;
  uint uVar7;
  int local_14;
  int local_10 [4];
  
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  local_14 = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingVariation;
  Map::Buildings::BuildingsState::updateGateDrawBridgeOpenCloseLogic(&DAT_BuildingsState);
  iVar2 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].someX =
       DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x + 3;
  DAT_BuildingsState.buildings[iVar2].someY = DAT_BuildingsState.buildings[iVar2].y + 2;
  if ((DAT_TileMapState.mapOrientation == 2) || (DAT_TileMapState.mapOrientation == 6)) {
    local_14 = local_14 + 1;
  }
  if (0x51 < local_14) {
    local_14 = 0x50;
  }
  DAT_BuildingsState.buildings[iVar2].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar2].displayOwnerFlag = 1;
  DAT_BuildingsState.buildings[iVar2].field20_0x38 = 0;
  DAT_BuildingsState.buildings[iVar2].field21_0x3c = 0;
  DAT_BuildingsState.buildings[iVar2].field22_0x40 = 0;
  DAT_BuildingsState.buildings[iVar2].field23_0x44 = 0;
  if (local_14 == 0x50) {
    DAT_BuildingsState.buildings[iVar2].field22_0x40 = 0xb;
  }
  else {
    DAT_BuildingsState.buildings[iVar2].field23_0x44 = 0xc;
  }
  DAT_BuildingsState.buildings[iVar2].field33_0x6c = 0;
  DAT_BuildingsState.buildings[iVar2].field34_0x70 = 0;
  DAT_BuildingsState.buildings[iVar2].field35_0x74 = 0;
  DAT_BuildingsState.buildings[iVar2].field36_0x78 = 0;
  DAT_BuildingsState.buildings[iVar2].field37_0x7c = 0;
  DAT_BuildingsState.buildings[iVar2].ownerFlagFrame = 0;
  DAT_BuildingsState.buildings[iVar2].field39_0x84 = 0;
  local_10[1] = 0;
  DAT_BuildingsState.buildings[iVar2].field40_0x88 = 0;
  local_10[0] = 0;
  local_10[2] = 0;
  local_10[3] = 0;
  iVar4 = 5 - (DAT_BuildingsState.buildings[iVar2].currentHealth * 5) /
              (int)DAT_BuildingsState.buildings[iVar2].maxHealth;
  if (iVar4 < 5) {
    if (iVar4 == 0) goto LAB_00423e8d;
  }
  else {
    iVar4 = 4;
  }
  if (0 < iVar4) {
    uVar6 = DAT_BuildingsState.buildings[iVar2].fireRelatedRNG1;
    uVar3 = (int)uVar6 >> 8;
    do {
      uVar7 = uVar6 & 0xf;
      uVar5 = uVar3 & 3;
      uVar6 = uVar6 + 1;
      uVar3 = uVar3 + 1;
      iVar4 = iVar4 + -1;
      local_10[uVar5] = uVar7 + 1;
    } while (iVar4 != 0);
  }
  if (local_14 == 0x50) {
    DAT_BuildingsState.buildings[iVar2].field33_0x6c = local_10[0];
    DAT_BuildingsState.buildings[iVar2].field34_0x70 = local_10[1];
    DAT_BuildingsState.buildings[iVar2].field35_0x74 = local_10[2];
    DAT_BuildingsState.buildings[iVar2].field36_0x78 = local_10[3];
  }
  else {
    DAT_BuildingsState.buildings[iVar2].field37_0x7c = local_10[0];
    DAT_BuildingsState.buildings[iVar2].ownerFlagFrame = local_10[1];
    DAT_BuildingsState.buildings[iVar2].field39_0x84 = local_10[2];
    DAT_BuildingsState.buildings[iVar2].field40_0x88 = local_10[3];
  }
LAB_00423e8d:
  DAT_BuildingsState.buildings[iVar2].field29_0x5c = 0;
  DAT_BuildingsState.buildings[iVar2].shouldRenderRoof = 0;
  DAT_BuildingsState.buildings[iVar2].animationIncrement = 1;
  DAT_BuildingsState.buildings[iVar2].renderAnimation = 1;
  bVar1 = DAT_BuildingsState.buildings[iVar2].pathLinkageRelated2;
  if (bVar1 == 0) {
    if (DAT_BuildingsState.buildings[iVar2].gateState == 10) {
      DAT_BuildingsState.buildings[iVar2].pathLinkageRelated2 = 1;
      DAT_BuildingsState.buildings[iVar2].gateState = 0xc;
      DAT_BuildingsState.buildings[iVar2].animationIndex = 0;
      return;
    }
  }
  else {
    if (bVar1 == 2) {
      if (DAT_BuildingsState.buildings[iVar2].gateState == 0xb) {
        DAT_BuildingsState.buildings[iVar2].pathLinkageRelated2 = 3;
        DAT_BuildingsState.buildings[iVar2].gateState = 0xc;
        DAT_BuildingsState.buildings[iVar2].animationIndex = 0;
      }
      if (local_14 != 0x50) {
        DAT_BuildingsState.buildings[iVar2].shouldRenderRoof = 6;
        return;
      }
      DAT_BuildingsState.buildings[iVar2].field29_0x5c = 0xc;
      return;
    }
    if (bVar1 == 1) {
      if (DAT_BuildingsState.buildings[iVar2].animationActive != 0) {
        if (DAT_BuildingsState.buildings[iVar2].animationIndex == 1) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar2].x,
                     (int)(short)DAT_BuildingsState.buildings[iVar2].y,FX_PC_DROP);
        }
        if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex == 0x14) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x
                     ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,FX_PC_SLAM);
        }
      }
      iVar2 = DAT_CurrentBuildingID;
      bVar1 = DAT_BuildingDefinedData.field142_0x6b44
              [DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex];
      if ('\0' < (char)bVar1) {
        if (local_14 != 0x50) {
          DAT_BuildingsState.buildings[DAT_CurrentBuildingID].shouldRenderRoof = (int)(char)bVar1;
          return;
        }
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field29_0x5c = (char)bVar1 + 6;
        return;
      }
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].pathLinkageRelated2 = 2;
      Map::Navigation::PathFindingState::updatePathLinkageTileMapRelatedToGates(iVar2);
      if (local_14 != 0x50) {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].shouldRenderRoof = 6;
        return;
      }
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field29_0x5c = 0xc;
      return;
    }
    if (bVar1 == 3) {
      if ((DAT_BuildingsState.buildings[iVar2].animationActive != 0) &&
         (DAT_BuildingsState.buildings[iVar2].animationIndex == 1)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar2].x,
                   (int)(short)DAT_BuildingsState.buildings[iVar2].y,FX_PC_LIFT);
      }
      iVar2 = DAT_CurrentBuildingID;
      bVar1 = DAT_BuildingDefinedData.field141_0x6b28
              [DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex];
      if ((char)bVar1 < '\x01') {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].pathLinkageRelated2 = 0;
        Map::Navigation::PathFindingState::updatePathLinkageTileMapRelatedToGates(iVar2);
        return;
      }
      if (local_14 == 0x50) {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field29_0x5c = (char)bVar1 + 6;
        return;
      }
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].shouldRenderRoof = (int)(char)bVar1;
    }
  }
  return;
}

