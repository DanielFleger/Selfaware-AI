// ================= _HoldStrong::Map::Units::UnitsState::setupUnitSharingTileIDs @ 0052f440 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Units::UnitsState::setupUnitSharingTileIDs
          (UnitsState *this,int unitID,int unitCurrentTilePosition)

{
  int iVar1;
  int iVar2;
  
  if (unitCurrentTilePosition != 0) {
    DAT_UnitsState.units[unitID].unitOrderWhenOnSameTile = 0;
    iVar1 = (int)(short)DAT_TileMapState.UnitLayer[unitCurrentTilePosition];
    if (iVar1 == unitID) {
      DAT_TileMapState.UnitLayer[unitCurrentTilePosition] =
           DAT_UnitsState.units[unitID].nextUnitOnTheSameTile;
      DAT_UnitsState.units[unitID].nextUnitOnTheSameTile = 0;
      return;
    }
    if (iVar1 != 0) {
      while (iVar2 = (int)(short)DAT_UnitsState.units[iVar1].nextUnitOnTheSameTile, iVar2 != unitID)
      {
        iVar1 = iVar2;
        if (iVar2 == 0) {
          return;
        }
      }
    }
    DAT_UnitsState.units[iVar1].nextUnitOnTheSameTile =
         DAT_UnitsState.units[unitID].nextUnitOnTheSameTile;
    DAT_UnitsState.units[unitID].nextUnitOnTheSameTile = 0;
  }
  return;
}


// ================= _HoldStrong::Map::Units::UnitsState::createUnitSelection @ 00535a30 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall _HoldStrong::Map::Units::UnitsState::createUnitSelection(UnitsState *this)

{
  int playerID;
  int iVar1;
  
  iVar1 = 0;
                    /* clear selected units */
  IO::LowLevelMemory::fillMemory_ByteValue
            (&DAT_LowLevelMemory,400,'\0',DAT_UnitsState.DAT_SelectedUnitsBitFlags);
  DAT_CurrentUnitSlotID = 1;
  playerID = DAT_GameSynchronyState.currentPlayerSlotID;
  if (1 < (int)DAT_UnitsState.maxUnitCount) {
    do {
      if ((((DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState == ULS_NORMAL) &&
           (DAT_UnitsState.units[DAT_CurrentUnitSlotID].dying == 0)) &&
          (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner == playerID)) &&
         ((DAT_UnitsState.units[DAT_CurrentUnitSlotID].isSelected != 0 &&
          ((DAT_UnitsState.units[DAT_CurrentUnitSlotID].ifSelectedThenPlayerID != playerID ||
           (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY)))))) {
        TribesState::addUnitToSelected(&DAT_TribesState,DAT_CurrentUnitSlotID);
        iVar1 = iVar1 + 1;
        playerID = DAT_GameSynchronyState.currentPlayerSlotID;
      }
      DAT_CurrentUnitSlotID = DAT_CurrentUnitSlotID + 1;
    } while ((int)DAT_CurrentUnitSlotID < (int)DAT_UnitsState.maxUnitCount);
    if (iVar1 != 0) {
      DAT_TribesState.DAT_CurrentTribeID =
           TribesState::getAvailableTribeID(&DAT_TribesState,playerID);
      DAT_GameSynchronyState.DAT_GameCommandParam0 = DAT_TribesState.DAT_CurrentTribeID;
      Synchrony::GameSynchronyState::queueCommand(&DAT_GameSynchronyState,GCT_UNITS_SELECT);
      return iVar1;
    }
  }
  return 0;
}


// ================= _HoldStrong::Map::Units::UnitsState::setupUnitSharingCurrentTilePosition @ 0053bb70 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Units::UnitsState::setupUnitSharingCurrentTilePosition
          (UnitsState *this,int unitID)

{
  setupUnitSharingTileIDs(&DAT_UnitsState,unitID,DAT_UnitsState.units[unitID].tile);
  return;
}


// ================= _HoldStrong::Map::Units::UnitsState::spawnUnit @ 0053e440 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Map::Units::UnitsState::spawnUnit
          (UnitsState *this,int playerID,int displayColor,int microXPosition,int microYPosition,
          int terrainHeight,UnitType unitType)

{
  dword dVar1;
  short sVar2;
  UnitLogicStateShort *pUVar3;
  int iVar4;
  int iVar5;
  short sVar6;
  int unitID;
  
  unitID = 1;
                    /* Loop until we find free slot. */
  pUVar3 = &DAT_UnitsState.units[1].logicalState;
  do {
    if (*pUVar3 == ULS_INVISIBLE) break;
    if (0x9c2 < unitID) {
      return 0;
    }
    unitID = unitID + 1;
    pUVar3 = pUVar3 + 0x248;
  } while (unitID < 0x9c4);
  if ((int)DAT_UnitsState.maxUnitCount <= unitID) {
    DAT_UnitsState.maxUnitCount = unitID + 1;
  }
  DAT_UnitsState.units[unitID].uid = DAT_GameCore.uniqueGameObjectTracker;
  dVar1 = DAT_GameCore.mapTimeInTicks;
  DAT_GameCore.uniqueGameObjectTracker = DAT_GameCore.uniqueGameObjectTracker + 1;
  DAT_UnitsState.units[unitID].logicalState = 1;
  DAT_UnitsState.units[unitID].owner = (short)playerID;
  DAT_UnitsState.units[unitID].terrainOrClimbHeight = (short)terrainHeight;
  DAT_UnitsState.units[unitID].microXPosition = (short)microXPosition + 4;
  DAT_UnitsState.units[unitID].time = dVar1;
  DAT_UnitsState.units[unitID].calculatedOwnerPlayerIndex = (int)(short)displayColor;
  DAT_UnitsState.units[unitID].microYPosition = (short)microYPosition + 4;
  DAT_UnitsState.units[unitID].facingDirection = 0;
  DAT_UnitsState.units[unitID].displayColorPlayerID = (short)displayColor;
  setUnitValues(&DAT_UnitsState,unitID,unitType);
  if (unitType == UT_S_TOWER) {
    DAT_UnitsState.units[unitID].calculatedOwnerPlayerIndex = 0;
    DAT_UnitsState.units[unitID].displayColorPlayerID = 0;
  }
  else if (unitType == UT_CAGEDOG) {
    DAT_UnitsState.units[unitID].calculatedOwnerPlayerIndex = 0;
  }
  iVar4 = (int)DAT_UnitsState.units[unitID].microXPosition;
  iVar5 = (int)DAT_UnitsState.units[unitID].microYPosition;
  sVar2 = (short)((int)(iVar5 + (iVar5 >> 0x1f & 7U)) >> 3);
  DAT_UnitsState.units[unitID].mimicCurrentYPosition = sVar2;
  DAT_UnitsState.units[unitID].y = sVar2;
  DAT_UnitsState.units[unitID].destinationY_2Unk = sVar2;
  sVar6 = (short)((int)(iVar4 + (iVar4 >> 0x1f & 7U)) >> 3);
  DAT_UnitsState.units[unitID].mimicCurrentXPosition = sVar6;
  DAT_UnitsState.units[unitID].x = sVar6;
  DAT_UnitsState.units[unitID].destinationX_2Unk = sVar6;
  DAT_UnitsState.units[unitID].movementRelated = 8;
  DAT_UnitsState.units[unitID].field108_0xe8 = 0;
  iVar4 = DAT_ViewportRenderState.translationMatrix[sVar2].addXgetTile;
  DAT_UnitsState.units[unitID].targetingType = 0;
  DAT_UnitsState.units[unitID].tile = sVar6 + iVar4;
  DAT_UnitsState.units[unitID].fixedRng = (int)SEC_RNG.currentNumber2;
  Random::RNG::nextRandomNumber2(&SEC_RNG);
  if (unitType == UT_S_CATAPULT) {
    if (DAT_GameSynchronyState.currentPlayerFullIDArray[playerID] == -1) {
      DAT_UnitsState.units[unitID].stoneAmmunition =
           (-(ushort)(DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) & 0xffec) + 0x28;
      goto LAB_0053e69d;
    }
  }
  else {
    if (unitType != UT_S_TREBUCHET) {
      if (unitType == UT_S_MANGONEL) {
        if ((short)DAT_TileMapState.BuildingLayer[DAT_UnitsState.units[unitID].tile] != 0) {
          DAT_BuildingsState.buildings
          [(short)DAT_TileMapState.BuildingLayer[DAT_UnitsState.units[unitID].tile]].
          containsSiegeMangonel1OrBallista2 = 1;
        }
      }
      else if (unitType == UT_S_BALLISTA) {
        if ((short)DAT_TileMapState.BuildingLayer[DAT_UnitsState.units[unitID].tile] != 0) {
          DAT_BuildingsState.buildings
          [(short)DAT_TileMapState.BuildingLayer[DAT_UnitsState.units[unitID].tile]].
          containsSiegeMangonel1OrBallista2 = 2;
        }
      }
      else if (unitType == UT_CHILD) {
        if ((DAT_UnitsState.units[unitID].fixedRng & 0x80) != 0) {
          DAT_UnitsState.units[unitID].spriteID = 0x81;
        }
        assignNameToUnit(&DAT_UnitsState,unitID);
      }
      goto LAB_0053e69d;
    }
    if (DAT_GameSynchronyState.currentPlayerFullIDArray[playerID] == -1) {
      DAT_UnitsState.units[unitID].stoneAmmunition =
           (-(ushort)(DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) & 0xffec) + 0x28;
      goto LAB_0053e69d;
    }
  }
  DAT_UnitsState.units[unitID].stoneAmmunition = 0x14;
LAB_0053e69d:
  commitPendingUnitPosition(&DAT_UnitsState,unitID);
  updateMicroPosition(&DAT_UnitsState,unitID);
  return unitID;
}


// ================= _HoldStrong::Map::Units::UnitsState::processUnitMove @ 00578c40 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

undefined4 __thiscall
_HoldStrong::Map::Units::UnitsState::processUnitMove(UnitsState *this,int unitID,int speedCategory)

{
  short *psVar1;
  char cVar2;
  UnitTypeShort UVar3;
  UnitStateShort UVar4;
  ushort uVar5;
  short sVar6;
  BuildingTypeShort BVar7;
  BOOLEnum BVar8;
  int iVar9;
  int iVar10;
  short sVar11;
  uint uVar12;
  uint y;
  int local_8;
  
  UVar3 = DAT_UnitsState.units[unitID].unitType;
  if ((UVar3 == UT_BURNINGMAN) ||
     (((UVar3 != UT_A_ASSASSIN ||
       ((((UVar4 = DAT_UnitsState.units[unitID].state.generic, UVar4 != US_ASSASSIN_THROWING_HOOK &&
          (UVar4 != US_ASSASSIN_START_CLIMBING_DOWN)) && (UVar4 != US_ASSASSIN_CLIMBING_UP)) &&
        (UVar4 != US_ASSASSIN_CLIMBING_DOWN)))) && (DAT_UnitsState.units[unitID].dying == 0)))) {
    sVar11 = DAT_UnitsState.units[unitID].tunnelerFinishedDigging;
    if (sVar11 != 5) {
      if ((sVar11 != 4) && (sVar11 != 2)) {
        DAT_UnitsState.units[unitID].movementRelated = 8;
        updateMicroPosition(&DAT_UnitsState,unitID);
        if ((DAT_UnitsState.units[unitID].climbDataID != 0) &&
           (BVar8 = updateClimbing(&DAT_UnitsState,unitID), BVar8 == FALSE)) {
          setDestinationForUnit
                    (&DAT_UnitsState,unitID,(int)DAT_UnitsState.units[unitID].destinationX_2Unk,
                     (int)DAT_UnitsState.units[unitID].destinationY_2Unk,0);
          changeDestinationByLeftover(&DAT_UnitsState,unitID);
        }
        return 0;
      }
      sVar11 = DAT_UnitsState.units[unitID].moveInstructionSpeedDelayTracker;
      DAT_UnitsState.units[unitID].field42_0x58 = 0;
      if (sVar11 != 0) {
        DAT_UnitsState.units[unitID].moveInstructionSpeedDelayTracker = sVar11 + -1;
      }
      sVar11 = DAT_UnitsState.units[unitID].moveDelay;
      if (sVar11 < 2) {
        DAT_UnitsState.units[unitID].moveDelay = 0;
      }
      else {
        DAT_UnitsState.units[unitID].moveDelay = sVar11 + -2;
      }
      iVar10 = speedCategory + DAT_UnitsState.units[unitID].field276_0x3d2;
      local_8 = 0;
      if (-1 < iVar10) {
        do {
          cVar2 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].field196_0x32d;
          if (cVar2 == '\x01') {
            sVar11 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].field234_0x37e;
            if ((sVar11 < 4) || (0xb < sVar11)) goto LAB_00579081;
LAB_00578dc6:
            psVar1 = &DAT_UnitsState.units[unitID].movementRelated;
            *psVar1 = *psVar1 + 1;
            sVar11 = DAT_UnitsState.units[unitID].movementRelated;
            DAT_UnitsState.units[unitID].field108_0xe8 = 0;
            if (sVar11 < 8) {
              if (DAT_UnitPropertiesDefinedData.field79_0x119cc
                  [DAT_UnitsState.units[unitID].facingDirection] <= (int)sVar11) {
                DAT_UnitsState.units[unitID].field108_0xe8 = 1;
              }
            }
            else {
              uVar5 = DAT_UnitsState.units[unitID].currentIndexInPathPlan;
              if ((DAT_UnitsState.units[unitID].totalSizeOfPathPlan <= (short)uVar5) &&
                 (DAT_UnitsState.units[unitID].field297_0x3f4 == 0)) {
                sVar11 = DAT_UnitsState.units[unitID].x;
                DAT_UnitsState.units[unitID].unknownMovementRelated_0x2d2 = 0;
                DAT_UnitsState.units[unitID].tunnelerFinishedDigging = 0;
                sVar6 = DAT_UnitsState.units[unitID].y;
                DAT_UnitsState.units[unitID].movementRelated = 8;
                DAT_UnitsState.units[unitID].destinationX_2Unk = sVar11;
                DAT_UnitsState.units[unitID].destinationY_2Unk = sVar6;
                return 0;
              }
              DAT_UnitsState.units[unitID].movementRelated = 0;
              uVar12 = (uint)(char)DAT_UnitsState.units[unitID].pathPlanStart[(int)(short)uVar5 / 2]
              ;
              if ((uVar5 & 1) == 0) {
                uVar12 = uVar12 & 0xf;
              }
              else {
                uVar12 = (int)uVar12 >> 4;
              }
              sVar11 = DAT_UnitsState.units[unitID].field297_0x3f4;
              DAT_UnitsState.units[unitID].facingDirection = (short)uVar12;
              if (sVar11 == 0) {
                DAT_UnitsState.units[unitID].currentIndexInPathPlan = uVar5 + 1;
              }
              if (DAT_UnitsState.units[unitID].field276_0x3d2 != 0) {
                saveUnitStateBeforeInterruption(unitID);
                DAT_UnitsState.units[unitID].movementRelated = 8;
                DAT_UnitsState.units[unitID].lookForEnemy = 0;
                DAT_UnitsState.units[unitID].state.generic = US_MELEE_ATTACK;
                DAT_UnitsState.units[unitID].SA = 0;
                DAT_UnitsState.units[unitID].animationCycleNumber = 0;
                return 0;
              }
              sVar6 = DAT_UnitsState.units[unitID].moveRelatedFlag;
              if (sVar6 != 1) {
                if ((sVar11 != 0) ||
                   (BVar8 = Navigation::PathFindingState::doMoveFromTileToTile
                                      (&DAT_PathFindingState,unitID,
                                       DAT_UnitsState.units[unitID].tile,
                                       (int)DAT_UnitsState.units[unitID].y,uVar12,(int)sVar6,
                                       (int)DAT_UnitsState.units[unitID].cannotClimb),
                   BVar8 == FALSE)) {
                  sVar11 = DAT_UnitsState.units[unitID].field297_0x3f4;
                  psVar1 = &DAT_UnitsState.units[unitID].field297_0x3f4;
                  DAT_UnitsState.units[unitID].movementRelated = 8;
                  if ((0 < sVar11) && (sVar11 = sVar11 + -1, *psVar1 = sVar11, 0 < sVar11)) {
                    return 0;
                  }
                  DAT_UnitsState.unknownInitially0_01 = DAT_UnitsState.unknownInitially0_01 + 1;
                  y = (uint)DAT_UnitsState.units[unitID].destinationYPosition;
                  uVar12 = (uint)DAT_UnitsState.units[unitID].destinationXPosition;
                  BVar8 = Rendering::ViewportRenderState::xyAreValid
                                    (&DAT_ViewportRenderState,uVar12,y);
                  if (BVar8 == FALSE) {
                    makeUnitStopWalkingByClearingPathProgressState(unitID);
LAB_005791c7:
                    UVar3 = DAT_UnitsState.units[unitID].unitType;
                    if (UVar3 == UT_LORD) {
                      return 0;
                    }
                    if (DAT_UnitsState.units[unitID].isSelectable_OR_matchTime != 0) {
                      return 0;
                    }
                    if (UVar3 == UT_CAGEDOG) {
                      makeUnitStopWalkingByClearingPathProgressState(unitID);
                      return 0;
                    }
                  }
                  else {
                    if ((int)(short)DAT_TileMapState.PathConnectionLayer
                                    [DAT_ViewportRenderState.translationMatrix[y].addXgetTile +
                                     uVar12] == 0) goto LAB_005791c7;
                    iVar10 = Navigation::PathFindingState::
                             calculateCanPlayerUnitsNavigateToAreaFromArea
                                       (&DAT_PathFindingState,
                                        (int)DAT_UnitsState.units[unitID].owner,
                                        (int)(short)DAT_TileMapState.PathConnectionLayer
                                                    [DAT_UnitsState.units[unitID].tile],
                                        (int)(short)DAT_TileMapState.PathConnectionLayer
                                                    [DAT_ViewportRenderState.translationMatrix[y].
                                                     addXgetTile + uVar12],0);
                    if (iVar10 != 0) goto LAB_0057928b;
                    UVar3 = DAT_UnitsState.units[unitID].unitType;
                    if (UVar3 == UT_LORD) {
                      return 0;
                    }
                    if (DAT_UnitsState.units[unitID].isSelectable_OR_matchTime != 0) {
                      return 0;
                    }
                    if (UVar3 == UT_CAGEDOG) {
                      makeUnitStopWalkingByClearingPathProgressState(unitID);
                      return 0;
                    }
                  }
                  if (DAT_UnitsState.units[unitID].state.generic != US_DISAPPEAR) {
                    DAT_UnitsState.units[unitID].state.generic = US_DISAPPEAR;
                    DAT_UnitsState.units[unitID].updateTickTracker = 0;
                    return 0;
                  }
LAB_0057928b:
                  BVar8 = setDestinationForUnit
                                    (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                                     (int)DAT_UnitsState.units[unitID].destinationXPosition,
                                     (int)DAT_UnitsState.units[unitID].destinationYPosition,0);
                  if (BVar8 == FALSE) {
                    *psVar1 = 0x28;
                    return 0;
                  }
                  changeDestinationByLeftover(&DAT_UnitsState,unitID);
                  return 0;
                }
                LandscapeState::spawnCrowFromNearbyTree(&DAT_LandscapeState,unitID);
              }
              sVar11 = DAT_UnitsState.units[unitID].y;
              iVar9 = DAT_UnitsState.units[unitID].tile;
              DAT_UnitsState.units[unitID].currentTilePosition_2Unk = iVar9;
              sVar6 = DAT_UnitsState.units[unitID].x;
              DAT_UnitsState.units[unitID].nextTileUnk =
                   DAT_TileMapState.directionTranslationMatrix[sVar11][uVar12] + iVar9;
              DAT_UnitsState.units[unitID].mimicCurrentXPosition =
                   DAT_TerrainDefinedData.clockwiseCardinalTranslationMatrix[uVar12].short.xOffset +
                   sVar6;
              DAT_UnitsState.units[unitID].mimicCurrentYPosition =
                   *(short *)((int)DAT_TerrainDefinedData.clockwiseCardinalTranslationMatrix +
                             uVar12 * 8 + 4) + sVar11;
              DAT_UnitsState.units[unitID].microXPosition = sVar6 * 8 + 4;
              DAT_UnitsState.units[unitID].microYPosition = sVar11 * 8 + 4;
            }
            setupUnitSharingCurrentTilePosition(&DAT_UnitsState,unitID);
            switch(DAT_UnitsState.units[unitID].facingDirection) {
            case 0:
              psVar1 = &DAT_UnitsState.units[unitID].microYPosition;
              *psVar1 = *psVar1 + -1;
              break;
            case 1:
              psVar1 = &DAT_UnitsState.units[unitID].microYPosition;
              *psVar1 = *psVar1 + -1;
            case 2:
              psVar1 = &DAT_UnitsState.units[unitID].microXPosition;
              *psVar1 = *psVar1 + 1;
              break;
            case 3:
              psVar1 = &DAT_UnitsState.units[unitID].microYPosition;
              *psVar1 = *psVar1 + 1;
              psVar1 = &DAT_UnitsState.units[unitID].microXPosition;
              *psVar1 = *psVar1 + 1;
              break;
            case 4:
              psVar1 = &DAT_UnitsState.units[unitID].microYPosition;
              *psVar1 = *psVar1 + 1;
              break;
            case 5:
              psVar1 = &DAT_UnitsState.units[unitID].microYPosition;
              *psVar1 = *psVar1 + 1;
            case 6:
              psVar1 = &DAT_UnitsState.units[unitID].microXPosition;
              *psVar1 = *psVar1 + -1;
              break;
            case 7:
              psVar1 = &DAT_UnitsState.units[unitID].microYPosition;
              *psVar1 = *psVar1 + -1;
              psVar1 = &DAT_UnitsState.units[unitID].microXPosition;
              *psVar1 = *psVar1 + -1;
            }
            commitPendingUnitPosition(&DAT_UnitsState,unitID);
            if (DAT_UnitsState.units[unitID].field108_0xe8 == 0) {
              adjustUnitMapOrientationRelatedPositionBasedOnMapOrientationCorrectedFacingDirection
                        (&DAT_UnitsState,unitID);
            }
            else {
              updateMicroPosition(&DAT_UnitsState,unitID);
              Buildings::BuildingsState::processDamageFromKillingPit(&DAT_BuildingsState,unitID);
              iVar9 = (int)(short)DAT_TileMapState.BuildingLayer[DAT_UnitsState.units[unitID].tile];
              if ((iVar9 != 0) &&
                 ((BVar7 = DAT_BuildingsState.buildings[iVar9].buildingType, BVar7 == BT_TOWER1 ||
                  (BVar7 == BT_TOWER4)))) {
                DAT_BuildingsState.buildings[iVar9].hasUnitsOntop = 1;
                DAT_BuildingsState.buildings[iVar9].field288_0x2fa = 100;
              }
            }
            DAT_UnitsState.units[unitID].field108_0xe8 = 0;
            updateUnitFadeAndVisibilityNearStructures(&DAT_UnitsState,unitID);
          }
          else {
            if (cVar2 != '\x02') goto LAB_00578dc6;
            sVar11 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].field234_0x37e;
            if (4 < sVar11) {
              if (sVar11 < 10) goto LAB_00578dc6;
              if (0xb < sVar11) {
                DAT_UnitsState.units[DAT_CurrentUnitSlotID].field234_0x37e = 3;
              }
            }
          }
LAB_00579081:
          local_8 = local_8 + 1;
        } while (local_8 <= iVar10);
      }
      return 1;
    }
    setupUnitSharingCurrentTilePosition(&DAT_UnitsState,unitID);
    commitPendingUnitPosition(&DAT_UnitsState,unitID);
    DAT_UnitsState.units[unitID].field42_0x58 = 0;
  }
  return 0;
}


