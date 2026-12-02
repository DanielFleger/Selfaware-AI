
// ================= _HoldStrong::Map::Buildings::BuildingsState::updateBuildings @ 00422e20 =================

/* WARNING: Enum "MappersEnumShort": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall _HoldStrong::Map::Buildings::BuildingsState::updateBuildings(BuildingsState *this)

{
  int *piVar1;
  uint *puVar2;
  BuildingLogicalStateShort BVar3;
  short sVar4;
  BuildingTypeShort BVar5;
  int iVar6;
  short *psVar7;
  int iVar8;
  
  DAT_BuildingsState.isFirstTickInLoop = (BOOLEnum)(DAT_GameCore.performedGameTicksThisLoop == 0);
  if (DAT_GameState.gameTicksLoadBalancer % 10 == 5) {
    DAT_BuildingsState.maxBuildingsCount = 0;
    DAT_CurrentBuildingID = 1;
    do {
      if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].logicalState != 0) {
        DAT_BuildingsState.maxBuildingsCount = DAT_CurrentBuildingID + 1;
      }
      DAT_CurrentBuildingID = DAT_CurrentBuildingID + 1;
    } while (DAT_CurrentBuildingID < 2000);
  }
  DAT_BuildingsState.structCount = 0;
  psVar7 = &DAT_GameState.playerDataArray[0].dogCageCount;
  DAT_AIVState.mapExtraInfo.playerTotalKillingPits[0] = 0;
  DAT_AIVState.mapExtraInfo.playerTotalKillingPits[1] = 0;
  DAT_AIVState.mapExtraInfo.playerTotalKillingPits[2] = 0;
  DAT_AIVState.mapExtraInfo.playerTotalKillingPits[3] = 0;
  DAT_AIVState.mapExtraInfo.playerTotalKillingPits[4] = 0;
  DAT_AIVState.mapExtraInfo.playerTotalKillingPits[5] = 0;
  DAT_AIVState.mapExtraInfo.playerTotalKillingPits[6] = 0;
  DAT_AIVState.mapExtraInfo.playerTotalKillingPits[7] = 0;
  DAT_AIVState.mapExtraInfo.playerTotalKillingPits[8] = 0;
  do {
    *psVar7 = 0;
    psVar7 = psVar7 + 0x1cfa;
  } while ((int)psVar7 < 0x1180156);
  DAT_BuildingsState.field1_0x4 = 0;
  DAT_CurrentBuildingID = 1;
  if (1 < DAT_BuildingsState.maxBuildingsCount) {
    do {
      iVar8 = DAT_CurrentBuildingID;
      if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].logicalState != 0) {
        DAT_BuildingsState.structCount = DAT_BuildingsState.structCount + 1;
        BVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].logicalState;
        if (BVar3 == BLS_INITIAL) {
          DAT_BuildingsState.buildings[DAT_CurrentBuildingID].logicalState = BLS_NORMAL;
        }
        else if (BVar3 == BLS_REMOVE) {
          deleteBuilding(&DAT_BuildingsState,DAT_CurrentBuildingID);
        }
        else {
          if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingType == BT_KILLINGPIT) {
            piVar1 = DAT_AIVState.mapExtraInfo.playerTotalKillingPits +
                     DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
            *piVar1 = *piVar1 + 1;
          }
          if (DAT_BuildingsState.buildings[iVar8].renderAnimation == 0) {
LAB_00422fc0:
            DAT_BuildingsState.buildings[iVar8].animationActive = 0;
          }
          else {
            piVar1 = &DAT_BuildingsState.buildings[iVar8].animStateCounter;
            *piVar1 = *piVar1 + 1;
            iVar6 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animStateCounter;
            iVar8 = DAT_CurrentBuildingID;
            if (iVar6 - DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animStateCounterTracker
                < DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animAdvanceThrottle)
            goto LAB_00422fc0;
            DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animStateCounterTracker = iVar6;
            psVar7 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex;
            *psVar7 = *psVar7 + DAT_BuildingsState.buildings[DAT_CurrentBuildingID].
                                animationIncrement;
            DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationActive = 1;
          }
          psVar7 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].recruitTimer;
          *psVar7 = *psVar7 + 1;
          if (99 < DAT_BuildingsState.buildings[DAT_CurrentBuildingID].recruitTimer) {
            DAT_BuildingsState.buildings[DAT_CurrentBuildingID].recruitTimer = 0;
          }
          puVar2 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].timeAlive;
          *puVar2 = *puVar2 + 1;
          sVar4 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
          if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].idleTimerUnk != 0) {
            if ((DAT_GameSynchronyState.currentPlayerFullIDArray[sVar4] == -1) &&
               (DAT_GameSynchronyState.currentAIArray[sVar4] != 0)) {
              psVar7 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].idleTimerUnk;
              *psVar7 = *psVar7 + -1;
            }
            else {
              DAT_BuildingsState.buildings[DAT_CurrentBuildingID].idleTimerUnk = 0;
            }
          }
          updateNeededEmployeeCount(&DAT_BuildingsState,DAT_CurrentBuildingID);
          psVar7 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field150_0x194;
          if (0 < DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field150_0x194) {
            *psVar7 = *psVar7 + -1;
          }
          iVar8 = DAT_CurrentBuildingID;
          piVar1 = &DAT_GameState.playerDataArray[sVar4].populationCap;
          *piVar1 = *piVar1 + (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].
                                   numberOfPopulationProvided;
                    /* update function happens here */
          (**(code **)(DAT_BuildingDefinedData.field0_0x0 +
                      (short)DAT_BuildingsState.buildings[iVar8].buildingType * 4 + 0x34))();
          if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].logicalState != 0) {
            if ((DAT_TileMapState.refreshRelatedTwo != 0) &&
               (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].gfxOffset != 0)) {
              TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,DAT_CurrentBuildingID);
            }
                    /* building is on fire */
            if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].fireDuration != 0) {
              if (DAT_GameState.gameTicksLoadBalancer % 0x14 == 5) {
                iVar8 = 1;
                switch(DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingType) {
                case BT_HOVEL:
                case BT_WOODCUTTERSHUT:
                case BT_HUNTERSHUT:
                case BT_WHEATFARM:
                case BT_HOPFARM:
                case BT_APPLEFARM:
                case BT_DAIRYFARM:
                  iVar8 = 4;
                }
                TileMapState::processDamageToBuilding
                          (&DAT_TileMapState,
                           DAT_BuildingsState.buildings[DAT_CurrentBuildingID].
                           currentTilePositionAdjusted,
                           (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x,
                           (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,iVar8,0
                           ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].
                                        ifFireThenResponsiblePlayer,FALSE,0);
                iVar8 = (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingType
                ;
                if ((iVar8 == 0x35) || (iVar8 - 0x37U < 5)) {
                  psVar7 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].currentHealth;
                  *psVar7 = *psVar7 + -1;
                  if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].currentHealth < 0x1ea) {
                    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].currentHealth = 500;
                    extinguishBuildingFire(&DAT_BuildingsState,DAT_CurrentBuildingID);
                    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].fireDuration = -1;
                  }
                }
              }
              psVar7 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].fireDuration;
              *psVar7 = *psVar7 + 1;
              spawnRandomFireEffectOnBuilding
                        (&DAT_BuildingsState,DAT_CurrentBuildingID,
                         (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].
                                     ifFireThenResponsiblePlayer);
            }
            if ((((DAT_BuildingsState.buildings[DAT_CurrentBuildingID].unknownSiegeTentRelated01 ==
                   2) && (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].attackWave == 0)) &&
                ((BVar5 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingType,
                 BVar5 == BT_FIREBALLISTA || (BVar5 == BT_CATAPULT)))) &&
               (((DAT_GameSynchronyState.currentPlayerFullIDArray[sVar4] == -1 &&
                 (DAT_GameSynchronyState.currentAIArray[sVar4] != 0)) &&
                (0x960 < (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].timeAlive)))) {
              DAT_BuildingsState.buildings[DAT_CurrentBuildingID].logicalState = BLS_REMOVE;
            }
            psVar7 = &DAT_BuildingsState.buildings[DAT_CurrentBuildingID].cooldownTimer;
            if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].cooldownTimer != 0) {
              *psVar7 = *psVar7 + -1;
            }
            iVar8 = 0;
            do {
              iVar6 = iVar8 + 1;
              DAT_BuildingsState.buildings[DAT_CurrentBuildingID].workers[iVar8] = 0;
              iVar8 = iVar6;
            } while (iVar6 < 4);
          }
        }
      }
      DAT_CurrentBuildingID = DAT_CurrentBuildingID + 1;
    } while (DAT_CurrentBuildingID < DAT_BuildingsState.maxBuildingsCount);
  }
  DAT_BuildingsState.field14_0x18e024 = 0;
  DAT_BuildingsState.field34_0x18e074 = 0;
  DAT_BuildingsState.unknownCountdown01 = 2000 - DAT_BuildingsState.structCount;
  if (0 < DAT_BuildingsState.field4_0x10) {
    DAT_BuildingsState.field4_0x10 = DAT_BuildingsState.field4_0x10 + -1;
  }
  return;
}


// ================= _HoldStrong::Game::GameStateStructures::processGameTick @ 0045cd10 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "MappersEnumShort": Some values do not have unique names */
/* WARNING: Enum "MappersEnumInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall _HoldStrong::Game::GameStateStructures::processGameTick(GameStateStructures *this)

{
  int *piVar1;
  DWORD DVar2;
  BOOLEnum BVar3;
  int *piVar4;
  int iVar5;
  
  DAT_RotateMapOrPullDownTerrain = 0;
  if (DAT_GameSynchronyState.saveRelated != 0) {
    if (DAT_GameSynchronyState.isHost == FALSE) {
      DAT_RotateMapOrPullDownTerrain = 0;
      return;
    }
    Synchrony::GameSynchronyState::checkGameLagStatusAndKickAccordingly(&DAT_GameSynchronyState);
    return;
  }
  if (DAT_GameSynchronyState.syncStatus != 0) {
    if (DAT_GameSynchronyState.isHost == FALSE) {
      if (DAT_GameSynchronyState.syncStatus == 10) {
        DAT_GameSynchronyState.syncStatus = 0xb;
        Synchrony::GameSynchronyState::queueCommand
                  (&DAT_GameSynchronyState,GCT_SHARE_GAME_STATE_PARTIAL_HASHES);
        return;
      }
      if (DAT_GameSynchronyState.syncStatus != 1) {
        if (DAT_GameSynchronyState.syncStatus != 3) {
          DAT_RotateMapOrPullDownTerrain = 0;
          return;
        }
        DAT_GameSynchronyState.syncStatus = 4;
        Synchrony::GameSynchronyState::queueCommand(&DAT_GameSynchronyState,GCT_SEND_KEEP_ALIVE);
        return;
      }
      DAT_GameSynchronyState.syncStatus = 2;
      Synchrony::GameSynchronyState::queueCommand(&DAT_GameSynchronyState,GCT_SHARE_DESYNC_HASHES);
      return;
    }
    if (DAT_GameSynchronyState.syncStatus == 10) {
      Synchrony::GameSynchronyState::checkLagAndSyncStatus(&DAT_GameSynchronyState);
      return;
    }
    if (DAT_GameSynchronyState.syncStatus != 1) {
      if (DAT_GameSynchronyState.syncStatus == 2) {
        Synchrony::GameSynchronyState::sendPendingResyncCommandsInBudget(&DAT_GameSynchronyState);
        return;
      }
      if (DAT_GameSynchronyState.syncStatus < 3) {
        DAT_RotateMapOrPullDownTerrain = 0;
        return;
      }
      Synchrony::GameSynchronyState::advanceSyncStatusAndKickLaggers(&DAT_GameSynchronyState);
      return;
    }
    Synchrony::GameSynchronyState::broadcastDesyncResyncCommands(&DAT_GameSynchronyState);
    return;
  }
  if ((DAT_GameSynchronyState.quitGameVoteRelated != 0) &&
     (DVar2 = timeGetTime(), 11000 < DVar2 - DAT_GameSynchronyState.quitGameVoteRequestTime)) {
    DAT_GameSynchronyState.DAT_GameCommandParam0 = 2;
    Synchrony::GameSynchronyState::queueCommand(&DAT_GameSynchronyState,GCT_SEND_QUIT_GAME_VOTE);
  }
  BVar3 = GameCore::getAreWeInAInGameMenu(&DAT_GameCore);
  if (BVar3 != FALSE) {
    if ((DAT_GameCore.gamePausedLogical != 0) && (7 < DAT_TileMapState.DAT_FutureMapOrientation))
    goto LAB_0045ce7c;
    BVar3 = GameCore::isGameHaltingMenuOpen(&DAT_GameCore);
    if (BVar3 == FALSE) {
      Random::RNG::nextRandomNumber2(&SEC_RNG);
      Random::RNG::nextRandomNumber1(&SEC_RNG);
      DAT_GameCore.mapTimeInTicks = DAT_GameCore.mapTimeInTicks + 1;
      processSingleTimeTick(&DAT_GameState);
    }
  }
  if (DAT_TileMapState.DAT_FutureMapOrientation < 8) {
    DAT_RotateMapOrPullDownTerrain = 1;
  }
LAB_0045ce7c:
  Map::TileMapState::processMapOrientationChange(&DAT_TileMapState);
  Map::TileMapState::updateShowHiLayerOrResetChangedLayer(&DAT_TileMapState);
  Map::TileMapState::rotateFearFactorBuildingVariations(&DAT_TileMapState);
  Map::Buildings::BuildingsState::updatePathLinkageForGatesKeepsSiegeTowers(&DAT_BuildingsState);
  Map::Navigation::PathFindingState::updateSeparateAreaTileMap(&DAT_PathFindingState,0);
  Map::TileMapState::updateLogicalTileMapRelatedSections(&DAT_TileMapState);
  Map::TileMapState::updateMacroLayer(&DAT_TileMapState);
                    /* called when rotating the screen */
  Map::TileMapState::updateGfxLayer(&DAT_TileMapState);
                    /* also called when rotating the screen */
  Map::TileMapState::updateGFXLayers(&DAT_TileMapState);
  Map::Navigation::PathFindingState::setChangedLayerZeroBasedOn40x40Layer(&DAT_PathFindingState,0);
  Map::Buildings::BuildingsState::subtractPitchAndMoatFromStartingGoldInSiegeThatMode
            (&DAT_BuildingsState);
  UI::MinimapViewState::clearOldSpawnMoment(&DAT_MinimapViewState);
                    /* Game ignores pause if certain right-click actions are made */
  if (DAT_RotateMapOrPullDownTerrain == 0) {
    if (0 < (int)DAT_GameCore.gamePausedLogical) {
      return;
    }
    if (DAT_GameCore.gamePausedLogical == 0) {
      BVar3 = GameCore::isGameHaltingMenuOpen(&DAT_GameCore);
      if (BVar3 != FALSE) {
        return;
      }
    }
    else {
      DAT_GameCore.gamePausedLogical = 0;
    }
  }
  if (((DAT_GameCore.gameMode_2 == GM_EDITOR) && (DAT_GameCore.isTimeHalted2 != 0)) ||
     (BVar3 = GameCore::getAreWeInAInGameMenu(&DAT_GameCore), BVar3 == FALSE)) {
    return;
  }
                    /* From here on only gets called if game is unpaused */
  resetCountsAndStatistics(&DAT_GameState);
  resetBuildingsCurrentIndexCounter(&DAT_GameState);
  Map::LandscapeState::updateWind(&DAT_LandscapeState);
  DAT_PathFindingState.field48_0x90 = 0;
  Map::Navigation::PathFindingState::updateClimbData(&DAT_PathFindingState);
  Map::Buildings::BuildingsState::updateBuildings(&DAT_BuildingsState);
  Map::TileMapState::updatePitchDitches(&DAT_TileMapState);
  Map::LandscapeState::updateTrees(&DAT_LandscapeState);
  Map::MapPropertiesState::processSingleplayerEvents(&DAT_MapPropertiesState);
  Synchrony::GameSynchronyState::checkSkirmishGameDefeat(&DAT_GameSynchronyState);
  AI::AIVState::updateBuildingsStateAndUpdateAIBuildingDecisions(&DAT_AIVState);
  Map::Units::TroopValueState::aiControlNonSkirmishUnitMovement(&DAT_TroopValueState);
  Map::Units::UnitsState::updateUnits(&DAT_UnitsState);
  Map::Entities::EntityState::updateEntities(&DAT_EntityState);
  Map::Units::UnitsState::removeUnitsSameTileLinkageIfNoLongerApplicable(&DAT_UnitsState);
  processFoodConsumption(&DAT_GameState);
  computePopulationStatistics(&DAT_GameState);
  Map::Units::TribesState::updateTribeUnitAssignments(&DAT_TribesState);
  Map::Units::TribesState::updateTribes(&DAT_TribesState);
  Map::Units::TribesState::spawnQueuedReinforcementWaves(&DAT_TribesState);
  Map::Units::TribesState::respawnDeer(&DAT_TribesState);
  Map::TileMapState::generateDustClouds(&DAT_TileMapState);
  Map::TileMapState::updateGameRelatedValue(&DAT_TileMapState);
  Global::DoNothing();
  Map::WallAndPitchState::updateDestructionConfirmationCountdown(&DAT_WallAndPitchState);
  UI::HoveredState::clearInvalidatedHoverStates(&DAT_HoveredState);
  if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
    DAT_GameState.mapAndTime.armySizeLimit = 10000;
    return;
  }
  iVar5 = 0;
  piVar4 = &DAT_GameState.playerDataArray[2].lordKilledByPlayerID;
  piVar1 = DAT_GameSynchronyState.currentAIArray + 1;
  do {
                    /* unrolled loop */
    if (((piVar1[-0x1b] != -1) || (*piVar1 != 0)) && (piVar4[-0xe7d] == 0)) {
      iVar5 = iVar5 + 1;
    }
    if (((piVar1[-0x1a] != -1) || (piVar1[1] != 0)) && (*piVar4 == 0)) {
      iVar5 = iVar5 + 1;
    }
    if (((piVar1[-0x19] != -1) || (piVar1[2] != 0)) && (piVar4[0xe7d] == 0)) {
      iVar5 = iVar5 + 1;
    }
    if (((piVar1[-0x18] != -1) || (piVar1[3] != 0)) && (piVar4[0x1cfa] == 0)) {
      iVar5 = iVar5 + 1;
    }
    piVar1 = piVar1 + 4;
    piVar4 = piVar4 + 0x39f4;
  } while ((int)piVar1 < 0x191dea0);
  if (iVar5 != 0) {
    DAT_GameState.mapAndTime.armySizeLimit = (int)(0x960 / (longlong)iVar5) + -0x28;
    return;
  }
  DAT_GameState.mapAndTime.armySizeLimit = 10000;
  return;
}


// ================= _HoldStrong::Synchrony::GameSynchronyState::determineGameTicksToPerform @ 00487a30 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Synchrony::GameSynchronyState::determineGameTicksToPerform
          (GameSynchronyState *this,int currentPlayerSlotID)

{
  int iVar1;
  int extraout_ECX;
  int iVar2;
  dword dVar3;
  int iVar4;
  
  dVar3 = DAT_GameSynchronyState.skirmishGameSpeedLevel;
  if (DAT_GameCore.gameSpeedLevel == 0) {
    DAT_GameCore.gameSpeedLevel = 0x28;
  }
  if ((DAT_GameCore.currentlyInGameUnk_0xa4 != TRUE) || (DAT_GameSynchronyState.DAT_GameHalted != 0)
     ) {
    return 0;
  }
  if ((DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) ||
     (DAT_GameSynchronyState.currentGameMode == GM_SKIRMISH_SINGLE_PLAYER)) {
    DAT_GameSynchronyState.mapTimeInTicksSinglePlayer = DAT_GameCore.mapTimeInTicks;
    dVar3 = DAT_GameCore.gameSpeedLevel;
    iVar2 = DAT_GameSynchronyState.field196_0x101ad4;
  }
  else {
                    /* Calculate multiplayer game speed. */
    DAT_GameCore.gameSpeedMultiplicator = 1;
    DAT_GameSynchronyState.field196_0x101ad4 = 0;
    computeLatencyAdjustmentFromMatchTimes(&DAT_GameSynchronyState,currentPlayerSlotID);
    iVar2 = *(int *)(extraout_ECX + 0x109eac);
    if ((-1 < *(int *)(extraout_ECX + 0x109eac)) &&
       (iVar4 = *(int *)(extraout_ECX + 0x109ea8), iVar2 = DAT_GameSynchronyState.field196_0x101ad4,
       0 < iVar4)) {
      iVar1 = *(int *)(extraout_ECX + 0x109ea8);
      if (*(int *)(extraout_ECX + 0x109ee8) + 0x4b < iVar1) {
        DAT_GameSynchronyState.field196_0x101ad4 = iVar4;
        if (*(int *)(extraout_ECX + 0x109260) < 1) {
          *(undefined4 *)(extraout_ECX + 0x109260) = 1;
        }
        dVar3 = *(dword *)(extraout_ECX + 0x109260);
        iVar2 = DAT_GameSynchronyState.field196_0x101ad4;
        if ((int)*(dword *)(extraout_ECX + 0x106e38) < (int)*(dword *)(extraout_ECX + 0x109260)) {
          dVar3 = *(dword *)(extraout_ECX + 0x106e38);
        }
      }
      else {
        iVar2 = iVar4;
        if ((5 < iVar1) &&
           (dVar3 = ((5 - iVar1) * 2) / 3 + *(int *)(extraout_ECX + 0x106e38), (int)dVar3 < 0xf)) {
          dVar3 = 0xf;
        }
      }
    }
  }
  DAT_GameSynchronyState.field196_0x101ad4 = iVar2;
  if ((int)DAT_GameCore.gameSpeedMultiplicator < 0) {
    iVar2 = (int)(-1000 / (longlong)(int)dVar3) * DAT_GameCore.gameSpeedMultiplicator;
  }
  else {
    iVar2 = (int)(1000 / (longlong)(int)dVar3);
    if (1 < (int)DAT_GameCore.gameSpeedMultiplicator) {
      iVar2 = (int)((longlong)
                    ((ulonglong)(uint)(iVar2 >> 0x1f) << 0x20 |
                    1000 / (longlong)(int)dVar3 & 0xffffffffU) /
                   (longlong)(int)DAT_GameCore.gameSpeedMultiplicator);
    }
  }
  iVar4 = DAT_MillisecCarry + (DAT_GameLoopStopwatch.duration_0x0 - iVar2);
  DAT_MillisecCarry = iVar4;
  if (iVar4 < 0) {
                    /* Wait */
    if (iVar4 < -iVar2) {
      DAT_MillisecCarry = iVar4 + iVar2;
      return 0;
    }
  }
  else {
                    /* Execute game ticks */
    if (((iVar2 < (int)DAT_GameCore.averageTimePerGameTick) && (iVar2 * 2 <= iVar4)) &&
       (iVar2 == (int)(1000 / (longlong)(int)dVar3))) {
                    /* Slow down */
      DAT_MillisecCarry = 0;
      return 2;
    }
    if ((((iVar2 * 7) / 10 < (int)DAT_GameCore.averageTimePerGameTick) && (iVar2 * 2 <= iVar4)) &&
       (iVar2 == (int)(1000 / (longlong)(int)dVar3))) {
                    /* Slow down */
      DAT_MillisecCarry = 0;
      return 3;
    }
    if (iVar2 * 10 < iVar4) {
                    /* Cap game ticks per rendering */
      DAT_MillisecCarry = 0;
      return 0xb;
    }
    if (iVar2 < iVar4) {
      DAT_MillisecCarry = iVar4 - (iVar4 / iVar2) * iVar2;
      return iVar4 / iVar2 + 1;
    }
  }
  return 1;
}


// ================= _HoldStrong::UI::MenuItemActionHandler_GameplayOptions_Buttons @ 00493d80 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __cdecl _HoldStrong::UI::MenuItemActionHandler_GameplayOptions_Buttons(int param_1,...)

{
  switch(param_1) {
  case 0x11:
    goto switchD_00493d93_caseD_11;
  case 0x12:
    DAT_GameCore.gameSpeedLevel = DAT_MenuTextInputState.field12_0x30;
    DAT_GameCore.settingBubbleHelp = DAT_MenuTextInputState.field14_0x38;
    DAT_GameCore.unusedOption1 = DAT_MenuTextInputState.field15_0x3c;
switchD_00493d93_caseD_11:
    MenuTextInputState::popModalDialog(&DAT_MenuTextInputState);
    return;
  default:
    return;
  case 0x21:
    DAT_MenuTextInputState.field14_0x38 = DAT_MenuTextInputState.field14_0x38 ^ 1;
    return;
  case 0x34:
    DAT_MenuTextInputState.field15_0x3c = DAT_MenuTextInputState.field15_0x3c == 0;
    return;
  }
}


// ================= _HoldStrong::Map::LandscapeState::updateTrees @ 004f3d60 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall _HoldStrong::Map::LandscapeState::updateTrees(LandscapeState *this)

{
  short *psVar1;
  uint uVar2;
  uint uVar3;
  bool bVar4;
  uint _balanceRNG;
  
  _balanceRNG = 0;
  DAT_GameState.mapAndTime.field3176_0x27c8 = 0;
  DAT_00ed31a0 = timeGetTime();
  if (DAT_GameState.gameTicksLoadBalancer % 10 == 8) {
    DAT_LandscapeState.maxTreeCount = 0;
    DAT_CurrentTreeID = 1;
    do {
      if (DAT_LandscapeState.trees[DAT_CurrentTreeID].state != 0) {
        DAT_LandscapeState.maxTreeCount = DAT_CurrentTreeID + 1;
      }
      DAT_CurrentTreeID = DAT_CurrentTreeID + 1;
    } while ((int)DAT_CurrentTreeID < 2000);
  }
                    /* 0 to 7 */
  uVar3 = DAT_GameState.gameTicksLoadBalancer & 0x80000007;
  if ((int)uVar3 < 0) {
                    /* -7 to 7 */
    uVar3 = (uVar3 - 1 | 0xfffffff8) + 1;
  }
  if (uVar3 == 4) {
    _balanceRNG = (byte)SEC_RNG.currentNumber2 & 0x3f;
  }
  bVar4 = DAT_GameCore.gameMode_2 != GM_EDITOR;
  DAT_LandscapeState.field0_0x0 = 0;
  if ((DAT_TileMapState.refreshRelatedOne == 0) || (DAT_TileMapState.flatViewToggleValue1 != 0)) {
    DAT_LandscapeState.field0_0x0 = 1;
  }
  DAT_GameState.mapAndTime.newOrganisms = 0;
  DAT_LandscapeState.DAT_TotalOrganisms = 0;
  DAT_CurrentTreeID = 1;
  if (1 < DAT_LandscapeState.maxTreeCount) {
    do {
      switch(DAT_LandscapeState.trees[DAT_CurrentTreeID].state) {
      case 0:
        break;
      case 1:
        DAT_LandscapeState.trees[DAT_CurrentTreeID].state = 2;
        break;
      default:
        DAT_LandscapeState.DAT_TotalOrganisms = DAT_LandscapeState.DAT_TotalOrganisms + 1;
        if (DAT_LandscapeState.wind.countdown <=
            (int)((byte)DAT_LandscapeState.trees[DAT_CurrentTreeID].yPosition & 0x1f)) {
          DAT_LandscapeState.trees[DAT_CurrentTreeID].one = (short)DAT_LandscapeState.wind.value;
        }
        if ((DAT_LandscapeState.trees[DAT_CurrentTreeID].one == 3) &&
           (DAT_LandscapeState.trees[DAT_CurrentTreeID].zeroUpTo2 == 0)) {
          DAT_LandscapeState.trees[DAT_CurrentTreeID].zeroUpTo2 = 1;
          DAT_LandscapeState.trees[DAT_CurrentTreeID].animationFrameIndex = 1;
          DAT_LandscapeState.trees[DAT_CurrentTreeID].field8_0x14 = DAT_00ed31a0;
        }
        if (DAT_LandscapeState.trees[DAT_CurrentTreeID].treeTypeRelated2 <=
            (int)(DAT_00ed31a0 - DAT_LandscapeState.trees[DAT_CurrentTreeID].field8_0x14)) {
          DAT_LandscapeState.trees[DAT_CurrentTreeID].field8_0x14 = DAT_00ed31a0;
          if (DAT_LandscapeState.trees[DAT_CurrentTreeID].one != 0) {
            psVar1 = &DAT_LandscapeState.trees[DAT_CurrentTreeID].animationFrameIndex;
            *psVar1 = *psVar1 + 1;
          }
        }
        psVar1 = &DAT_LandscapeState.trees[DAT_CurrentTreeID].rng200till300;
        if (DAT_LandscapeState.trees[DAT_CurrentTreeID].rng200till300 != 0) {
          *psVar1 = *psVar1 + -1;
        }
        uVar2 = DAT_CurrentTreeID;
        if (bVar4 && uVar3 == 4) {
          updateTreeStage(&DAT_LandscapeState,DAT_CurrentTreeID,_balanceRNG);
        }
        DAT_CurrentTreeID = uVar2;
        (*(&DAT_OrganismDefinedData.PTR_FUN_UpdateTree)
          [(short)DAT_LandscapeState.trees[uVar2].treeType])();
        if (DAT_LandscapeState.trees[DAT_CurrentTreeID].field92_0x98 != 0) {
          if (DAT_LandscapeState.trees[DAT_CurrentTreeID].treeType != TT_APPLEUnk) {
            DAT_GameState.mapAndTime.field3176_0x27c8 =
                 DAT_GameState.mapAndTime.field3176_0x27c8 + 1;
          }
          if (1 < DAT_LandscapeState.trees[DAT_CurrentTreeID].field92_0x98) {
            psVar1 = &DAT_LandscapeState.trees[DAT_CurrentTreeID].field92_0x98;
            *psVar1 = *psVar1 + -1;
          }
        }
        break;
      case 3:
        removeTree(&DAT_LandscapeState,DAT_CurrentTreeID);
        break;
      case 4:
        if (DAT_LandscapeState.field0_0x0 == 0) {
          DAT_LandscapeState.trees[DAT_CurrentTreeID].animationFrameUnk =
               DAT_LandscapeState.trees[DAT_CurrentTreeID].animationFrame2Unk;
        }
        else {
          DAT_LandscapeState.trees[DAT_CurrentTreeID].animationFrameUnk = 0;
        }
      }
      DAT_CurrentTreeID = DAT_CurrentTreeID + 1;
    } while ((int)DAT_CurrentTreeID < DAT_LandscapeState.maxTreeCount);
  }
  return;
}


// ================= _HoldStrong::Map::Units::UnitsState::updateUnits @ 00579300 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall _HoldStrong::Map::Units::UnitsState::updateUnits(UnitsState *this)

{
  int *piVar1;
  undefined1 *puVar2;
  short *psVar3;
  UnitLogicStateShort *pUVar4;
  byte bVar5;
  ushort uVar6;
  BuildingTypeShort BVar7;
  UnitTypeShort UVar8;
  short sVar9;
  UnitStateShort UVar10;
  int iVar11;
  uint uVar12;
  int *piVar13;
  dword dVar14;
  byte *pbVar15;
  uint y;
  byte bVar16;
  short sVar17;
  uint uVar18;
  uint uVar19;
  
  uVar19 = (int)SEC_RNG.currentNumber2 & 0x8000000f;
  if ((int)uVar19 < 0) {
    uVar19 = (uVar19 - 1 | 0xfffffff0) + 1;
  }
  IO::LowLevelMemory::fillMemory_ByteValue
            (&DAT_LowLevelMemory,0x13a10,'\0',DAT_TileMapState.OccupancyLayer);
  DAT_GameState.playerDataArray[0].healerCount = 0;
  DAT_GameState.playerDataArray[1].healerCount = 0;
  DAT_GameState.playerDataArray[2].healerCount = 0;
  DAT_GameState.playerDataArray[3].healerCount = 0;
  DAT_GameState.playerDataArray[4].healerCount = 0;
  DAT_GameState.playerDataArray[5].healerCount = 0;
  DAT_GameState.playerDataArray[6].healerCount = 0;
  DAT_GameState.playerDataArray[7].healerCount = 0;
  DAT_GameState.playerDataArray[8].healerCount = 0;
  DAT_UnitsState.DAT_UnitCount = 0;
  DAT_UnitsState.maxUnitCount = 0;
  DAT_CurrentUnitSlotID = 1;
  do {
    uVar18 = DAT_CurrentUnitSlotID;
    if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState != ULS_INVISIBLE) {
      DAT_UnitsState.maxUnitCount = DAT_CurrentUnitSlotID + 1;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].field250_0x39a = 0;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].attackedBy = 0;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].huntedBy = 0;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].field282_0x3dc = 0;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].field46_0x64 = 0;
                    /* This literally does nothing, this variable is not used elsewhere, what the
                       hell? */
      psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetShootRelated;
      if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetShootRelated != 0) {
        *psVar3 = *psVar3 + -1;
      }
      uVar18 = DAT_CurrentUnitSlotID;
      if ((DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic == US_DETERMINE_NEXT_STATEUnk)
         && (iVar11 = isUnitRegisteredOnItsOwnTile(&DAT_UnitsState,DAT_CurrentUnitSlotID),
            iVar11 == 0)) {
        DAT_UnitsState.DAT_LostChimps = DAT_UnitsState.DAT_LostChimps + 1;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
        uVar18 = DAT_CurrentUnitSlotID;
      }
      sVar17 = DAT_UnitsState.units[uVar18].owner;
      if (DAT_GameSynchronyState.currentPlayerFullIDArray[sVar17] == -1) {
        DAT_UnitsState.units[uVar18].siegeTargetPlayerID =
             (short)DAT_GameState.playerDataArray[sVar17].attackedPlayerID;
      }
      else {
        DAT_UnitsState.units[uVar18].siegeTargetPlayerID = 0;
      }
      if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].blessedAmount == 0) {
        uVar18 = DAT_CurrentUnitSlotID;
        if (DAT_UnitPropertiesDefinedData.DAT_NotBlessableUnits
            [(short)DAT_UnitsState.units[DAT_CurrentUnitSlotID].unitType] == 0) {
          piVar13 = &DAT_GameState.playerDataArray[sVar17].unblessedPeopleCountUnk;
          goto LAB_005794f3;
        }
      }
      else {
        piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].blessedAmount;
        *piVar13 = *piVar13 + -1;
        piVar13 = &DAT_GameState.playerDataArray[sVar17].blessedPeopleCountUnk;
LAB_005794f3:
        uVar18 = DAT_CurrentUnitSlotID;
        *piVar13 = *piVar13 + 1;
      }
      uVar12 = uVar18 & 0x8000000f;
      if ((int)uVar12 < 0) {
        uVar12 = (uVar12 - 1 | 0xfffffff0) + 1;
      }
      if (uVar12 == uVar19) {
        iVar11 = DAT_UnitsState.units[uVar18].tile;
        if (((((DAT_TileMapState.PathConnectionLayer[iVar11] == 0) &&
              ((DAT_TileMapState.LogicLayer[iVar11] & 0x40000000U) == 0)) &&
             (DAT_UnitsState.units[uVar18].moveRelatedFlag != 1)) &&
            ((uVar6 = DAT_TileMapState.BuildingLayer[iVar11], uVar6 == 0 ||
             (((DAT_BuildingsState.buildings[(short)uVar6].logicalState == BLS_NORMAL &&
               (BVar7 = DAT_BuildingsState.buildings[(short)uVar6].buildingType,
               DAT_BuildingDefinedData.DAT_BuildingIsGateHouseArray[(short)BVar7] == 0)) &&
              (BVar7 != BT_DRAWBRIDGE)))))) &&
           (DAT_UnitsState.units[uVar18].state.generic != US_DISAPPEAR)) {
          if (DAT_UnitsState.units[uVar18].unitType == UT_CHICKEN) {
            Audio::SFX::SFXState::playSFXAtLocation
                      (&DAT_SFXState,(int)DAT_UnitsState.units[uVar18].x,
                       (int)DAT_UnitsState.units[uVar18].y,FX_CHICKEN_FLAP);
            uVar18 = DAT_CurrentUnitSlotID;
          }
          if ((999 < (int)(DAT_GameCore.mapTimeInTicks - DAT_UnitsState.units[uVar18].time)) &&
             (UVar8 = DAT_UnitsState.units[uVar18].unitType, UVar8 != UT_S_TOWER)) {
            if (UVar8 == UT_LORD) {
              y = (uint)DAT_UnitsState.units[uVar18].targetY_2;
              uVar12 = (uint)DAT_UnitsState.units[uVar18].targetX_2;
              setPositionOfUnit(&DAT_UnitsState,uVar18,uVar12,y,
                                (uint)*(byte *)(DAT_ViewportRenderState.translationMatrix[y].
                                                addXgetTile + 0x1d32c38 + uVar12));
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded =
                   DNE_DESTINATION_HAS_BEEN_SET;
              uVar18 = DAT_CurrentUnitSlotID;
            }
            else {
              DAT_UnitsState.units[uVar18].state.generic = US_DISAPPEAR;
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
              uVar18 = DAT_CurrentUnitSlotID;
            }
          }
        }
        UVar8 = DAT_UnitsState.units[uVar18].unitType;
        if (((UVar8 == UT_S_CATAPULT) || (UVar8 == UT_S_FBALLISTA)) &&
           ((DAT_TileMapState.LogicLayer[DAT_UnitsState.units[uVar18].tile] & 0x50000000U) != 0)) {
          DAT_UnitsState.units[uVar18].state.generic = US_DISAPPEAR;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
          uVar18 = DAT_CurrentUnitSlotID;
        }
      }
      if ((DAT_UnitsState.units[uVar18].logicalState == ULS_NORMAL) &&
         (((DAT_UnitsState.units[uVar18].x == 0 || (DAT_UnitsState.units[uVar18].y == 0)) ||
          (DAT_UnitsState.units[uVar18].tile < 0)))) {
        DAT_UnitsState.units[uVar18].state.generic = US_DISAPPEAR;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
        uVar18 = DAT_CurrentUnitSlotID;
      }
    }
    DAT_CurrentUnitSlotID = uVar18 + 1;
  } while ((int)DAT_CurrentUnitSlotID < 0x9c4);
  DAT_CurrentUnitSlotID = 1;
  if (1 < (int)DAT_UnitsState.maxUnitCount) {
    do {
      if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState != ULS_INVISIBLE) {
        if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic == US_MELEE_ATTACK) {
          sVar17 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].attackedUnitID;
          psVar3 = &DAT_UnitsState.units[sVar17].attackedBy;
          *psVar3 = *psVar3 + 1;
          if ((int)DAT_UnitsState.units[sVar17].attackedUnitID != DAT_CurrentUnitSlotID) {
            psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].attackedBy;
            *psVar3 = *psVar3 + 1;
          }
          if ((DAT_UnitsState.units[sVar17].attackedBy == 1) &&
             (DAT_UnitsState.units[sVar17].unknownTestAgainst0_1 == 0)) {
            DAT_GameCore.cowPoisonTrackerUnk = DAT_GameCore.cowPoisonTrackerUnk + 1;
          }
        }
        sVar17 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].movementType_OR_targetUnitID;
        if (sVar17 != 0) {
          psVar3 = &DAT_UnitsState.units[sVar17].huntedBy;
          *psVar3 = *psVar3 + 1;
        }
        sVar17 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].field283_0x3de;
        if (sVar17 != 0) {
          psVar3 = &DAT_UnitsState.units[sVar17].field282_0x3dc;
          *psVar3 = *psVar3 + 1;
        }
        psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].field100_0xd0;
        if (0 < DAT_UnitsState.units[DAT_CurrentUnitSlotID].field100_0xd0) {
          *psVar3 = *psVar3 + -1;
        }
      }
      DAT_CurrentUnitSlotID = DAT_CurrentUnitSlotID + 1;
    } while ((int)DAT_CurrentUnitSlotID < (int)DAT_UnitsState.maxUnitCount);
  }
  uVar19 = DAT_GameCore.mapTimeInTicks & 0x3f;
  piVar13 = &DAT_GameState.playerDataArray[1].idlePeasantsCount;
  do {
    piVar13[0x15e] = 0;
    *piVar13 = 0;
    piVar13[0x15f] = 0;
    piVar13[0x160] = 0;
    piVar13[0x161] = 0;
    piVar13[0x374] = 0;
    piVar13[0x376] = 0;
    piVar13[-5] = 0;
    piVar13[-4] = 0;
    piVar13[0xf] = 0;
    piVar13[0x398] = 0;
    piVar13[0x10] = 0;
    piVar13[0x11] = 0;
    piVar13[0x12] = 0;
    piVar13[0x13] = 0;
    piVar13[0x14] = 0;
    piVar13[0x15] = 0;
    piVar13[0x16] = 0;
    piVar13[0x17] = 0;
    piVar13[0x18] = 0;
    piVar13[0x19] = 0;
    piVar13[0x36c] = 0;
    if (uVar19 == 0) {
      piVar13[0x35f] = 0;
    }
    piVar13 = piVar13 + 0xe7d;
  } while ((int)piVar13 < 0x117f2f8);
  DAT_CurrentUnitSlotID = 1;
  if (1 < (int)DAT_UnitsState.maxUnitCount) {
    do {
      if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState != ULS_INVISIBLE) {
        DAT_UnitsState.DAT_UnitCount = DAT_UnitsState.DAT_UnitCount + 1;
        if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].field67_0x90 != 0) {
          stampOccupancyFlagOnSurroundingTiles(&DAT_UnitsState,DAT_CurrentUnitSlotID);
        }
        uVar19 = DAT_CurrentUnitSlotID;
        DAT_TileMapState.OccupancyLayer[DAT_UnitsState.units[DAT_CurrentUnitSlotID].tile] =
             DAT_TileMapState.OccupancyLayer[DAT_UnitsState.units[DAT_CurrentUnitSlotID].tile] |
             DAT_UnitsState.units[DAT_CurrentUnitSlotID].occupancyOrFlag;
        piVar13 = DAT_UnitsState.unitCountOfSelection + uVar19 * 0x124 + -9;
        if (DAT_UnitsState.units[uVar19].isSelectable_OR_matchTime == 0) {
switchD_00579a5d_caseD_3:
        }
        else {
          sVar17 = DAT_UnitsState.units[uVar19].owner;
          if ((DAT_GameCore.mapTimeInTicks & 0x3f) == 0) {
            piVar13 = &DAT_GameState.playerDataArray[sVar17].totalTroopValue;
            iVar11 = TroopValueState::getValueOfTroopType
                               (&DAT_TroopValueState,
                                (int)(short)DAT_UnitsState.units[uVar19].unitType);
            *piVar13 = *piVar13 + iVar11;
            uVar19 = DAT_CurrentUnitSlotID;
            if ((char)DAT_UnitsState.units[DAT_CurrentUnitSlotID].firstNameIndex < '\x01') {
                    /* Every 0x3f ticks, assign names to citizen units */
              assignNameToUnit(&DAT_UnitsState,DAT_CurrentUnitSlotID);
              uVar19 = DAT_CurrentUnitSlotID;
            }
          }
          UVar8 = DAT_UnitsState.units[uVar19].unitType;
          if (UVar8 == UT_A_HARCHER) {
            DAT_TileMapState.SEC_TileMap1104[DAT_UnitsState.units[uVar19].tile] = '\x06';
          }
          else if (UVar8 == UT_A_FIRETHROWER) {
            writeSixToTileMap1104InAllDirections(&DAT_UnitsState,uVar19,6);
            uVar19 = DAT_CurrentUnitSlotID;
          }
          UVar8 = DAT_UnitsState.units[uVar19].unitType;
          piVar13 = DAT_UnitsState.unitCountOfSelection + uVar19 * 0x124 + -9;
          if (UVar8 == UT_LORD) goto switchD_00579a5d_caseD_3;
          sVar9 = DAT_UnitsState.units[uVar19].aiUnitBehaviourType;
          if (sVar9 == 10) {
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalAttackingEngineerTroops;
            *piVar1 = *piVar1 + 1;
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalAttackTroops;
            *piVar1 = *piVar1 + 1;
            goto LAB_00579bff;
          }
          if (UVar8 == UT_E_ENGINEER) goto switchD_00579a5d_caseD_3;
                    /* fixme: TODO, review this bit, cannot be true! */
          switch(sVar9) {
          case 0:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalTroopsType0;
            *piVar1 = *piVar1 + 1;
            break;
          case 1:
          case 4:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalDefensiveTroopsUnk;
            *piVar1 = *piVar1 + 1;
            break;
          case 2:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalRaidingTroopsUnk;
            *piVar1 = *piVar1 + 1;
            break;
          default:
            goto switchD_00579a5d_caseD_3;
          case 6:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalTroopsType6;
            *piVar1 = *piVar1 + 1;
            break;
          case 7:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalTroopsType7;
            *piVar1 = *piVar1 + 1;
            break;
          case 0xb:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalDiggingUnitTroops;
            *piVar1 = *piVar1 + 1;
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalAttackTroops;
            *piVar1 = *piVar1 + 1;
            break;
          case 0xc:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalAssassinTroops;
            *piVar1 = *piVar1 + 1;
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalAttackTroops;
            *piVar1 = *piVar1 + 1;
            break;
          case 0xd:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalUnit2Troops;
            *piVar1 = *piVar1 + 1;
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalAttackTroops;
            *piVar1 = *piVar1 + 1;
            break;
          case 0xe:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalLaddermenTroops;
            *piVar1 = *piVar1 + 1;
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalAttackTroops;
            *piVar1 = *piVar1 + 1;
            break;
          case 0xf:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalTunnelerTroops;
            *piVar1 = *piVar1 + 1;
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalAttackTroops;
            *piVar1 = *piVar1 + 1;
            break;
          case 0x10:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalUnitPatrolTroops;
            *piVar1 = *piVar1 + 1;
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalAttackTroops;
            *piVar1 = *piVar1 + 1;
            break;
          case 0x11:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalUnitBackupTroops;
            *piVar1 = *piVar1 + 1;
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalAttackTroops;
            *piVar1 = *piVar1 + 1;
            break;
          case 0x12:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalUnitEngageTroops;
            *piVar1 = *piVar1 + 1;
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalAttackTroops;
            *piVar1 = *piVar1 + 1;
            break;
          case 0x13:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalUnitSiegeDefTroops;
            *piVar1 = *piVar1 + 1;
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalAttackTroops;
            *piVar1 = *piVar1 + 1;
            break;
          case 0x14:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalMaxDefaultTroops;
            *piVar1 = *piVar1 + 1;
            piVar1 = &DAT_GameState.playerDataArray[sVar17].totalAttackTroops;
            *piVar1 = *piVar1 + 1;
            break;
          case 0x15:
            piVar1 = &DAT_GameState.playerDataArray[sVar17].harassingSiegeEnginesCountUnk;
            *piVar1 = *piVar1 + 1;
          }
        }
LAB_00579bff:
        if ((((*(short *)((int)piVar13 + 0x6a2) == 0x16) ||
             (*(short *)((int)piVar13 + 0x6a2) == 0x46)) &&
            (((short)piVar13[0x235] == 5 || ((short)piVar13[0x235] == 6)))) &&
           ((iVar11 = (int)(short)piVar13[0x256], 0 < iVar11 &&
            (DAT_UnitsState.units[iVar11].uid == piVar13[0x1ad])))) {
          DAT_UnitsState.units[iVar11].field250_0x39a = 1;
          uVar19 = DAT_CurrentUnitSlotID;
        }
        if ((DAT_UnitsState.units[uVar19].enemyNoticeFrequencyUnk != 0) &&
           (uVar18 = DAT_UnitsState.units[uVar19].enemyNoticeFrequencyUnk,
           (DAT_GameState.mapAndTime.totalGameTicksUnk & uVar18) ==
           (DAT_UnitsState.units[uVar19].fixedRng & uVar18))) {
          if (DAT_UnitsState.units[uVar19].owner == 0) {
            iVar11 = computeDistanceToNearestEnemyForLegacyMissions(&DAT_UnitsState,uVar19);
            DAT_UnitsState.units[uVar19].closestEnemyMicroDistance = (short)iVar11;
            uVar19 = DAT_CurrentUnitSlotID;
          }
          else {
            dVar14 = findNearestEnemyAndHeadTowardsIt(&DAT_UnitsState,uVar19);
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].closestEnemyMicroDistance = (short)dVar14;
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].assassinsMicroDistanceToEnemyUnk =
                 DAT_UnitsState.unitDistanceComputationResultUnk;
            uVar19 = DAT_CurrentUnitSlotID;
          }
        }
        psVar3 = &DAT_UnitsState.units[uVar19].lookForEnemy;
        if (DAT_UnitsState.units[uVar19].lookForEnemy < 0) {
          *psVar3 = *psVar3 + 1;
        }
        else {
          *psVar3 = 0;
        }
        psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].unknownMovementRelated_0x2d2;
        if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].unknownMovementRelated_0x2d2 < 0) {
          *psVar3 = *psVar3 + 1;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].SA = 0;
        if (DAT_TileMapState.refreshRelatedOne != 0) {
          bVar16 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].heightDiv10;
          if (bVar16 != 0) {
            puVar2 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].field_0x83;
            *puVar2 = *puVar2 - *(char *)((int)&DAT_UnitPropertiesDefinedData +
                                         (DAT_UpdateUnitsTracker - (uint)bVar16) * 4 + 0x11a24);
            if (100 < (byte)DAT_UnitsState.units[DAT_CurrentUnitSlotID].field_0x83) {
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].field_0x83 = 0;
            }
            if ((int)((byte)DAT_UnitsState.units[DAT_CurrentUnitSlotID].heightDiv10 + 0xd) <=
                DAT_UpdateUnitsTracker) {
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].heightDiv10 = 0;
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].field_0x83 = 0;
            }
          }
        }
      }
      DAT_CurrentUnitSlotID = DAT_CurrentUnitSlotID + 1;
    } while ((int)DAT_CurrentUnitSlotID < (int)DAT_UnitsState.maxUnitCount);
  }
  Entities::EntityState::recountActiveFires(&DAT_EntityState);
  Entities::EntityState::flagUnitsWithActiveEntity(&DAT_EntityState);
  DAT_CurrentUnitSlotID = 1;
  if (1 < (int)DAT_UnitsState.maxUnitCount) {
    do {
      pUVar4 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState;
      switch(DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState) {
      case ULS_INVISIBLE:
        break;
      case 1:
        *pUVar4 = ULS_NORMAL;
      default:
        goto switchD_00579e2c_caseD_2;
      case ULS_REMOVE:
        deleteUnit(&DAT_UnitsState,DAT_CurrentUnitSlotID);
        break;
      case ULS_TRANSITIONING:
        changeUnitType(&DAT_UnitsState,DAT_CurrentUnitSlotID);
switchD_00579e2c_caseD_2:
        piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationTicker;
        *piVar13 = *piVar13 + 1;
        iVar11 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationTicker;
        if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSpeed +
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationLeapTicksTotal < iVar11) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationLeapTicksTotal = iVar11;
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber;
          *piVar13 = *piVar13 + 1;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumberHasJustIncremented = TRUE;
          uVar19 = DAT_CurrentUnitSlotID;
          if (999 < DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber = 0;
          }
        }
        else {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumberHasJustIncremented = FALSE
          ;
          uVar19 = DAT_CurrentUnitSlotID;
        }
        sVar17 = (short)DAT_TileMapState.mapOrientation;
        if (DAT_UnitsState.units[uVar19].field42_0x58 == 0) {
          if (DAT_UnitsState.units[uVar19].state.generic != US_MELEE_ATTACK) {
            sVar17 = DAT_UnitsState.units[uVar19].facingDirection - sVar17;
            goto LAB_00579f48;
          }
          DAT_UnitsState.units[uVar19].facingDirectionMapOrientationCorrected =
               *(short *)&DAT_UnitsState.units[uVar19].field_0x2b6 - sVar17;
        }
        else {
          sVar17 = (short)DAT_TileMapState.field84_0x5548a4 - sVar17;
LAB_00579f48:
          DAT_UnitsState.units[uVar19].facingDirectionMapOrientationCorrected = sVar17;
        }
        psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirectionMapOrientationCorrected
        ;
        if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirectionMapOrientationCorrected < 0)
        {
          *psVar3 = *psVar3 + 8;
        }
        uVar19 = DAT_CurrentUnitSlotID;
        sVar17 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
        piVar13 = &DAT_GameState.playerDataArray[sVar17].countEntities;
        *piVar13 = *piVar13 + 1;
        if (DAT_UnitPropertiesDefinedData.DAT_COMPUTER_MANAGED
            [(short)DAT_UnitsState.units[uVar19].unitType] != 0) {
          piVar13 = &DAT_GameState.playerDataArray[sVar17].currentPopulation_2;
          *piVar13 = *piVar13 + 1;
        }
        DAT_UnitHasBecomeIdle = 0;
        if (((((DAT_UnitsState.units[uVar19].dying != 0) &&
              (UVar10 = DAT_UnitsState.units[uVar19].state.generic, UVar10 != US_DISAPPEAR)) &&
             (UVar8 = DAT_UnitsState.units[uVar19].unitType, UVar8 != UT_BURNINGMAN)) &&
            ((UVar8 != UT_BURNING_ANIMAL_BIG && (UVar8 != UT_BURNING_ANIMAL_SMALL)))) &&
           (((short)UVar10 < 0x6f || (0x75 < (short)UVar10)))) {
          DAT_UnitsState.units[uVar19].state.generic = US_DEATH_01;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber = 0;
          uVar19 = DAT_CurrentUnitSlotID;
        }
        if (DAT_UnitPropertiesDefinedData.DAT_COMPUTER_CONTROLLED
            [(short)DAT_UnitsState.units[uVar19].unitType] != 0) {
          sVar17 = DAT_UnitsState.units[uVar19].workplaceBuildingID_1;
          if (DAT_BuildingsState.buildings[sVar17].uid ==
              DAT_UnitsState.units[uVar19].workplaceBuildingUID) {
            if (DAT_BuildingsState.buildings[sVar17].sleeping != false) {
              makeUnitStopWalkingByClearingPathProgressState(uVar19);
              if (7 < DAT_UnitsState.units[DAT_CurrentUnitSlotID].movementRelated) {
                DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_TRANSITIONING;
                DAT_UnitsState.units[DAT_CurrentUnitSlotID].unitTypeToChangeInto = UT_PEASANT;
                DAT_UnitsState.units[DAT_CurrentUnitSlotID].state_2 = 0;
                DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1 = 0;
                clearHiddenFlagAndUpdatePosition(&DAT_UnitsState,DAT_CurrentUnitSlotID);
              }
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].disappearFadeAlphaCountdown = 0;
              uVar19 = DAT_CurrentUnitSlotID;
            }
          }
          else {
            makeUnitStopWalkingByClearingPathProgressState(uVar19);
            uVar19 = DAT_CurrentUnitSlotID;
            if (7 < DAT_UnitsState.units[DAT_CurrentUnitSlotID].movementRelated) {
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_TRANSITIONING;
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].unitTypeToChangeInto = UT_PEASANT;
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].state_2 = 0;
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1 = 0;
              clearHiddenFlagAndUpdatePosition(&DAT_UnitsState,DAT_CurrentUnitSlotID);
              uVar19 = DAT_CurrentUnitSlotID;
            }
          }
        }
        DAT_UnitsState.units[uVar19].field134_0x2ac = 0;
        processMeleeInitiation(&DAT_UnitsState,DAT_CurrentUnitSlotID);
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].field147_0x2c4 =
             (short)DAT_UnitsState.units[DAT_CurrentUnitSlotID].state;
        if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState != ULS_TRANSITIONING) {
                    /* Update unit state */
          (**(code **)(DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingDown +
                      (short)DAT_UnitsState.units[DAT_CurrentUnitSlotID].unitType * 4 + 0x14))();
        }
        uVar19 = DAT_CurrentUnitSlotID;
        UVar10 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].field147_0x2c4;
        if (((UVar10 != DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic) &&
            ((UVar10 == (US_DEATH_02|US_STAND_UPUnk|US_RELOAD_WEAPONUnk) || (UVar10 == US_DIG)))) &&
           (iVar11 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].digTileTarget,
           DAT_TileMapState.moats[iVar11].owner != 0)) {
          pbVar15 = &DAT_TileMapState.moats[iVar11].someCountDown;
          *pbVar15 = *pbVar15 - 0x14;
        }
        DAT_UnitsState.units[uVar19].field44_0x5c = 0;
        if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].usingTeleport == 0) {
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].field216_0x354;
                    /* Not climbing */
          *piVar13 = *piVar13 + 1;
          iVar11 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].field216_0x354;
          if ((int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].calculatedMovementSpeed +
              (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].stateBasedSpeed +
              (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].moveDelay <
              iVar11 - DAT_UnitsState.units[DAT_CurrentUnitSlotID].field215_0x350) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].field215_0x350 = iVar11;
            psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].movementRunUpTime;
            if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].movementRunUpTime < 1) {
              *psVar3 = 0;
            }
            else {
              *psVar3 = *psVar3 + -1;
            }
            iVar11 = processUnitMove(&DAT_UnitsState,DAT_CurrentUnitSlotID,
                                     (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                                          stateBasedSpeed);
            if (iVar11 != 0) {
              if (((DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic ==
                    US_MOVE_TO_DESTINATION) &&
                  (DAT_UnitsState.units[DAT_CurrentUnitSlotID].disappearFadeAlphaCountdown != 0)) &&
                 (DAT_UnitsState.units[DAT_CurrentUnitSlotID].fadeType == 0)) {
                DAT_UnitsState.units[DAT_CurrentUnitSlotID].disappearFadeAlphaCountdown = 0;
              }
              psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].field234_0x37e;
              *psVar3 = *psVar3 + 1;
              if (0xf < DAT_UnitsState.units[DAT_CurrentUnitSlotID].field234_0x37e) {
                DAT_UnitsState.units[DAT_CurrentUnitSlotID].field234_0x37e = 0;
              }
              psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].field233_0x37c;
              *psVar3 = *psVar3 + 2;
              if (0xd < DAT_UnitsState.units[DAT_CurrentUnitSlotID].field233_0x37c) {
                DAT_UnitsState.units[DAT_CurrentUnitSlotID].field233_0x37c = 0;
              }
              psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].field231_0x378;
              *psVar3 = *psVar3 + 2;
              if (0xf < DAT_UnitsState.units[DAT_CurrentUnitSlotID].field231_0x378) {
                DAT_UnitsState.units[DAT_CurrentUnitSlotID].field231_0x378 = 0;
              }
              psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].field271_0x3c6;
              *psVar3 = *psVar3 + 1;
              if (0x11 < DAT_UnitsState.units[DAT_CurrentUnitSlotID].field271_0x3c6) {
                DAT_UnitsState.units[DAT_CurrentUnitSlotID].field271_0x3c6 = 0;
              }
              psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].field329_0x428;
              *psVar3 = *psVar3 + 1;
              if (0x17 < DAT_UnitsState.units[DAT_CurrentUnitSlotID].field329_0x428) {
                DAT_UnitsState.units[DAT_CurrentUnitSlotID].field329_0x428 = 0;
              }
            }
            psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].field232_0x37a;
            *psVar3 = *psVar3 + 1;
            if (0xb < DAT_UnitsState.units[DAT_CurrentUnitSlotID].field232_0x37a) {
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].field232_0x37a = 0;
            }
            calculateUnitMovementSpeed(&DAT_UnitsState,DAT_CurrentUnitSlotID);
          }
        }
        else {
                    /* Climbing */
          unitClimbing(&DAT_UnitsState,DAT_CurrentUnitSlotID);
        }
        recomputeUnitStandingHeight(&DAT_UnitsState,DAT_CurrentUnitSlotID);
        switch(DAT_UnitsState.units[DAT_CurrentUnitSlotID].field_0x30_animRelated) {
        case 8:
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber =
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                    facingDirectionMapOrientationCorrected +
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset;
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber;
          *piVar13 = *piVar13 + DAT_UnitsState.units[DAT_CurrentUnitSlotID].field231_0x378 * 8;
          if (((DAT_UnitsState.units[DAT_CurrentUnitSlotID].unitType == UT_A_HARCHER) &&
              (sVar17 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].horseArcherShootingVariation,
              sVar17 != 4)) && ((sVar17 != 5 && (sVar17 != 6)))) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].imageIDUnk =
                 DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber;
          }
          break;
        case 9:
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber =
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                    facingDirectionMapOrientationCorrected +
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset;
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber;
          *piVar13 = *piVar13 + (DAT_UnitsState.units[DAT_CurrentUnitSlotID].field231_0x378 * 8) / 2
          ;
          break;
        case 0xc:
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber =
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                    facingDirectionMapOrientationCorrected +
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset;
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber;
          *piVar13 = *piVar13 + DAT_UnitsState.units[DAT_CurrentUnitSlotID].field232_0x37a * 8;
          break;
        case 0xe:
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber =
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                    facingDirectionMapOrientationCorrected +
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset;
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber;
          *piVar13 = *piVar13 + DAT_UnitsState.units[DAT_CurrentUnitSlotID].field233_0x37c * 8;
          break;
        case 0x10:
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber =
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                    facingDirectionMapOrientationCorrected +
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset;
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber;
          *piVar13 = *piVar13 + DAT_UnitsState.units[DAT_CurrentUnitSlotID].field234_0x37e * 8;
          if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].unitType == UT_A_HARCHER) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].imageIDUnk =
                 DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber;
          }
          if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].unitType == UT_E_KNIGHT) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].imageIDUnk =
                 DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber;
            if ((DAT_CurrentUnitSlotID & 1) == 0) {
              if (((DAT_UnitsState.units[DAT_CurrentUnitSlotID].stateBasedSpeed != 0) &&
                  ((DAT_UnitsState.units[DAT_CurrentUnitSlotID].movementType_OR_targetUnitID != 0 ||
                   (DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetingType ==
                    UIT_UNIT_ATTACK_UNIT)))) &&
                 (DAT_UnitsState.units[DAT_CurrentUnitSlotID].totalSizeOfPathPlan + -0x10 <=
                  (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].currentIndexInPathPlan)) {
                piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].imageIDUnk;
                *piVar13 = *piVar13 + 0x80;
              }
            }
            else {
              piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].imageIDUnk;
              *piVar13 = *piVar13 + 0x270;
            }
          }
          break;
        case 0x11:
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber =
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirectionMapOrientationCorrected *
               0x10 + DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset;
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber;
          *piVar13 = *piVar13 + (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].field234_0x37e;
          break;
        case 0x12:
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber =
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                    facingDirectionMapOrientationCorrected +
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset;
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber;
          *piVar13 = *piVar13 + DAT_UnitsState.units[DAT_CurrentUnitSlotID].field271_0x3c6 * 8;
          break;
        case 0x13:
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].imageIDUnk =
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                    facingDirectionMapOrientationCorrected +
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset;
          goto LAB_0057a907;
        case 0x14:
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].imageIDUnk =
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                    facingDirectionMapOrientationCorrected +
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset;
LAB_0057a907:
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].imageIDUnk;
          *piVar13 = *piVar13 +
                     ((int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].field231_0x378 / 2) * 8;
          break;
        case 0x15:
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber =
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                    facingDirectionMapOrientationCorrected +
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset;
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber;
          *piVar13 = *piVar13 + DAT_UnitsState.units[DAT_CurrentUnitSlotID].field234_0x37e * 8;
          iVar11 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                   facingDirectionMapOrientationCorrected + 0x80 +
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset;
          goto LAB_0057a7de;
        case 0x16:
          uVar19 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                        facingDirectionMapOrientationCorrected + 4U & 0x80000007;
          if ((int)uVar19 < 0) {
            uVar19 = (uVar19 - 1 | 0xfffffff8) + 1;
          }
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber = uVar19 + 0x151;
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber;
          *piVar13 = *piVar13 +
                     ((byte)DAT_UnitsState.units[DAT_CurrentUnitSlotID].field234_0x37e & 3) * 8;
          uVar19 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                        facingDirectionMapOrientationCorrected + 4U & 0x80000007;
          if ((int)uVar19 < 0) {
            uVar19 = (uVar19 - 1 | 0xfffffff8) + 1;
          }
          iVar11 = uVar19 + 0x1d1;
LAB_0057a7de:
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].imageIDUnk = iVar11;
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].imageIDUnk;
          *piVar13 = *piVar13 + DAT_UnitsState.units[DAT_CurrentUnitSlotID].field234_0x37e * 8;
          break;
        case 0x18:
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber =
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                    facingDirectionMapOrientationCorrected +
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset;
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber;
          *piVar13 = *piVar13 + DAT_UnitsState.units[DAT_CurrentUnitSlotID].field329_0x428 * 8;
          break;
        case 99:
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].imageID2 =
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                    facingDirectionMapOrientationCorrected +
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset;
          piVar13 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].imageID2;
          *piVar13 = *piVar13 +
                     ((int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].field231_0x378 / 2) * 8;
        }
        psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].unitSpeedMatchingRelatedUnk;
        if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].unitSpeedMatchingRelatedUnk != 0) {
          *psVar3 = *psVar3 + -1;
        }
        bVar16 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].fadeType;
        if (bVar16 != 0) {
          if (bVar16 == 1) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].disappearFadeAlphaCountdown =
                 (byte)DAT_UnitPropertiesDefinedData.ANIM_FadeAlpha_Values_1_2
                       [(char)DAT_UnitsState.units[DAT_CurrentUnitSlotID].fadeCounter];
          }
          else {
            if (bVar16 == 2) {
              bVar16 = (byte)DAT_UnitPropertiesDefinedData.ANIM_FadeAlpha_Values_1_2
                             [(char)DAT_UnitsState.units[DAT_CurrentUnitSlotID].fadeCounter];
            }
            else {
              bVar5 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].fadeCounter;
              if (bVar16 == 3) {
                bVar16 = (byte)DAT_UnitPropertiesDefinedData.ANIM_FadeAlpha_Values_3[(char)bVar5];
              }
              else {
                bVar16 = (byte)DAT_UnitPropertiesDefinedData.ANIM_FadeAlpha_Values_4[(char)bVar5];
              }
            }
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].disappearFadeAlphaCountdown = bVar16;
          }
          pbVar15 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].fadeCounter;
          *pbVar15 = *pbVar15 + 1;
          if ((char)DAT_UnitsState.units[DAT_CurrentUnitSlotID].disappearFadeAlphaCountdown < '\x01'
             ) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].fadeType = 0;
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].fadeCounter = 0;
          }
        }
        break;
      case 5:
        *pUVar4 = 1;
      }
      DAT_CurrentUnitSlotID = DAT_CurrentUnitSlotID + 1;
    } while ((int)DAT_CurrentUnitSlotID < (int)DAT_UnitsState.maxUnitCount);
  }
  if (DAT_TileMapState.refreshRelatedOne == 0) {
    DAT_UpdateUnitsTracker = 0;
    return;
  }
  DAT_UpdateUnitsTracker = DAT_UpdateUnitsTracker + 1;
  return;
}

