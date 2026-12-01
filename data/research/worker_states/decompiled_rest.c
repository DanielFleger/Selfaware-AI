// ================= _HoldStrong::Map::Buildings::BuildingsState::growWheat @ 0040cc30 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Buildings::BuildingsState::growWheat(BuildingsState *this,int buildingID)

{
  byte bVar1;
  int iVar2;
  int *piVar3;
  int iVar4;
  int iVar5;
  int iVar6;
  int iVar7;
  int local_10;
  int local_c;
  int local_8;
  int local_4;
  
  iVar6 = 0;
  iVar7 = 0;
  iVar4 = 0;
  iVar5 = 0;
  local_10 = 0;
  local_c = 0;
  local_8 = 0;
  piVar3 = &DAT_BuildingsState.buildings[buildingID].tileRef2;
  local_4 = 9;
  do {
    iVar2 = piVar3[-1];
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if (('\x01' < (char)bVar1) && ((char)bVar1 < 'g')) {
      DAT_TileMapState.DamageLayer[iVar2] = bVar1 + 1;
    }
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if ((char)bVar1 < '\x01') {
      local_10 = local_10 + 1;
    }
    else if ((char)bVar1 < '\x02') {
      iVar6 = iVar6 + 1;
    }
    else if ((('\x04' < (char)bVar1) && ('\a' < (char)bVar1)) && ('\n' < (char)bVar1)) {
      if ((char)bVar1 < 'e') {
        iVar7 = iVar7 + 1;
      }
      else if ('e' < (char)bVar1) {
        if ((char)bVar1 < 'g') {
          local_c = local_c + 1;
        }
        else if ((char)bVar1 < 'x') {
          local_8 = local_8 + 1;
        }
        else if (bVar1 == 0x78) {
          iVar4 = iVar4 + 1;
        }
        else if (bVar1 == 0x79) {
          iVar5 = iVar5 + 1;
        }
      }
    }
    iVar2 = *piVar3;
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if (('\x01' < (char)bVar1) && ((char)bVar1 < 'g')) {
      DAT_TileMapState.DamageLayer[iVar2] = bVar1 + 1;
    }
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if ((char)bVar1 < '\x01') {
      local_10 = local_10 + 1;
    }
    else if ((char)bVar1 < '\x02') {
      iVar6 = iVar6 + 1;
    }
    else if ((('\x04' < (char)bVar1) && ('\a' < (char)bVar1)) && ('\n' < (char)bVar1)) {
      if ((char)bVar1 < 'e') {
        iVar7 = iVar7 + 1;
      }
      else if ('e' < (char)bVar1) {
        if ((char)bVar1 < 'g') {
          local_c = local_c + 1;
        }
        else if ((char)bVar1 < 'x') {
          local_8 = local_8 + 1;
        }
        else if (bVar1 == 0x78) {
          iVar4 = iVar4 + 1;
        }
        else if (bVar1 == 0x79) {
          iVar5 = iVar5 + 1;
        }
      }
    }
    iVar2 = piVar3[1];
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if (('\x01' < (char)bVar1) && ((char)bVar1 < 'g')) {
      DAT_TileMapState.DamageLayer[iVar2] = bVar1 + 1;
    }
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if ((char)bVar1 < '\x01') {
      local_10 = local_10 + 1;
    }
    else if ((char)bVar1 < '\x02') {
      iVar6 = iVar6 + 1;
    }
    else if ((('\x04' < (char)bVar1) && ('\a' < (char)bVar1)) && ('\n' < (char)bVar1)) {
      if ((char)bVar1 < 'e') {
        iVar7 = iVar7 + 1;
      }
      else if ('e' < (char)bVar1) {
        if ((char)bVar1 < 'g') {
          local_c = local_c + 1;
        }
        else if ((char)bVar1 < 'x') {
          local_8 = local_8 + 1;
        }
        else if (bVar1 == 0x78) {
          iVar4 = iVar4 + 1;
        }
        else if (bVar1 == 0x79) {
          iVar5 = iVar5 + 1;
        }
      }
    }
    iVar2 = piVar3[2];
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if (('\x01' < (char)bVar1) && ((char)bVar1 < 'g')) {
      DAT_TileMapState.DamageLayer[iVar2] = bVar1 + 1;
    }
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if ((char)bVar1 < '\x01') {
      local_10 = local_10 + 1;
    }
    else if ((char)bVar1 < '\x02') {
      iVar6 = iVar6 + 1;
    }
    else if ((('\x04' < (char)bVar1) && ('\a' < (char)bVar1)) && ('\n' < (char)bVar1)) {
      if ((char)bVar1 < 'e') {
        iVar7 = iVar7 + 1;
      }
      else if ('e' < (char)bVar1) {
        if ((char)bVar1 < 'g') {
          local_c = local_c + 1;
        }
        else if ((char)bVar1 < 'x') {
          local_8 = local_8 + 1;
        }
        else if (bVar1 == 0x78) {
          iVar4 = iVar4 + 1;
        }
        else if (bVar1 == 0x79) {
          iVar5 = iVar5 + 1;
        }
      }
    }
    piVar3 = piVar3 + 4;
    local_4 = local_4 + -1;
  } while (local_4 != 0);
  if (3 < iVar5) {
    *(undefined2 *)&DAT_BuildingsState.buildings[buildingID].wheatGrowStateRelated = 8;
    return;
  }
  if ((0xb < iVar7) || ((iVar7 != 0 && (iVar4 != 0)))) {
    *(undefined2 *)&DAT_BuildingsState.buildings[buildingID].wheatGrowStateRelated = 6;
    return;
  }
  if (iVar5 != 0) {
    *(undefined2 *)&DAT_BuildingsState.buildings[buildingID].wheatGrowStateRelated = 8;
    return;
  }
  if (local_10 == 0) {
    if (iVar4 != 0) {
      *(undefined2 *)&DAT_BuildingsState.buildings[buildingID].wheatGrowStateRelated = 3;
      return;
    }
    if (local_c != 0) {
      *(undefined2 *)&DAT_BuildingsState.buildings[buildingID].wheatGrowStateRelated = 3;
      return;
    }
    if (local_8 == 0) {
      *(ushort *)&DAT_BuildingsState.buildings[buildingID].wheatGrowStateRelated =
           (-(ushort)(iVar6 != 0) & 3) + 2;
      return;
    }
  }
  *(undefined2 *)&DAT_BuildingsState.buildings[buildingID].wheatGrowStateRelated = 3;
  return;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::growHops @ 0040ebf0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Buildings::BuildingsState::growHops(BuildingsState *this,int buildingID)

{
  byte bVar1;
  int iVar2;
  int *piVar3;
  int iVar4;
  int iVar5;
  int iVar6;
  int local_4;
  
  iVar6 = 0;
  iVar5 = 0;
  iVar4 = 0;
  piVar3 = &DAT_BuildingsState.buildings[buildingID].tileRef2;
  local_4 = 6;
  do {
    iVar2 = piVar3[-1];
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if ('\x01' < (char)bVar1) {
      if ((char)bVar1 < 'U') {
        if (((char)bVar1 < 'P') && ('\x1f' < (char)bVar1)) {
          DAT_TileMapState.DamageLayer[iVar2] = 0;
        }
        else {
          DAT_TileMapState.DamageLayer[iVar2] = bVar1 + 1;
        }
      }
      else {
        DAT_TileMapState.DamageLayer[iVar2] = 0;
      }
    }
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if ((char)bVar1 < '\x02') {
      iVar6 = iVar6 + 1;
    }
    else if ('\r' < (char)bVar1) {
      if ((char)bVar1 < '\x1c') {
        iVar5 = iVar5 + 1;
      }
      else if ('P' < (char)bVar1) {
        iVar4 = iVar4 + 1;
      }
    }
    iVar2 = *piVar3;
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if ('\x01' < (char)bVar1) {
      if ((char)bVar1 < 'U') {
        if (((char)bVar1 < 'P') && ('\x1f' < (char)bVar1)) {
          DAT_TileMapState.DamageLayer[iVar2] = 0;
        }
        else {
          DAT_TileMapState.DamageLayer[iVar2] = bVar1 + 1;
        }
      }
      else {
        DAT_TileMapState.DamageLayer[iVar2] = 0;
      }
    }
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if ((char)bVar1 < '\x02') {
      iVar6 = iVar6 + 1;
    }
    else if ('\r' < (char)bVar1) {
      if ((char)bVar1 < '\x1c') {
        iVar5 = iVar5 + 1;
      }
      else if ('P' < (char)bVar1) {
        iVar4 = iVar4 + 1;
      }
    }
    iVar2 = piVar3[1];
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if ('\x01' < (char)bVar1) {
      if ((char)bVar1 < 'U') {
        if (((char)bVar1 < 'P') && ('\x1f' < (char)bVar1)) {
          DAT_TileMapState.DamageLayer[iVar2] = 0;
        }
        else {
          DAT_TileMapState.DamageLayer[iVar2] = bVar1 + 1;
        }
      }
      else {
        DAT_TileMapState.DamageLayer[iVar2] = 0;
      }
    }
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if ((char)bVar1 < '\x02') {
      iVar6 = iVar6 + 1;
    }
    else if ('\r' < (char)bVar1) {
      if ((char)bVar1 < '\x1c') {
        iVar5 = iVar5 + 1;
      }
      else if ('P' < (char)bVar1) {
        iVar4 = iVar4 + 1;
      }
    }
    iVar2 = piVar3[2];
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if ('\x01' < (char)bVar1) {
      if ((char)bVar1 < 'U') {
        if (((char)bVar1 < 'P') && ('\x1f' < (char)bVar1)) {
          DAT_TileMapState.DamageLayer[iVar2] = 0;
        }
        else {
          DAT_TileMapState.DamageLayer[iVar2] = bVar1 + 1;
        }
      }
      else {
        DAT_TileMapState.DamageLayer[iVar2] = 0;
      }
    }
    bVar1 = DAT_TileMapState.DamageLayer[iVar2];
    if ((char)bVar1 < '\x02') {
      iVar6 = iVar6 + 1;
    }
    else if ('\r' < (char)bVar1) {
      if ((char)bVar1 < '\x1c') {
        iVar5 = iVar5 + 1;
      }
      else if ('P' < (char)bVar1) {
        iVar4 = iVar4 + 1;
      }
    }
    piVar3 = piVar3 + 4;
    local_4 = local_4 + -1;
  } while (local_4 != 0);
  if (5 < iVar5) {
    *(undefined2 *)&DAT_BuildingsState.buildings[buildingID].wheatGrowStateRelated = 5;
    return;
  }
  if ((iVar5 != 0) && (iVar4 != 0)) {
    *(undefined2 *)&DAT_BuildingsState.buildings[buildingID].wheatGrowStateRelated = 5;
    return;
  }
  *(ushort *)&DAT_BuildingsState.buildings[buildingID].wheatGrowStateRelated = (iVar6 != 0) + 2;
  return;
}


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


// ================= _HoldStrong::Map::LandscapeState::damageTreeAndTriggerDeathIfDepleted @ 004f3010 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

undefined4 __thiscall
_HoldStrong::Map::LandscapeState::damageTreeAndTriggerDeathIfDepleted
          (LandscapeState *this,int treeID,undefined4 param_2,int param_3)

{
  undefined2 *puVar1;
  
  if (((DAT_LandscapeState.trees[treeID].uid == param_3) &&
      (DAT_LandscapeState.trees[treeID].zeroUpTo2 == 0)) &&
     (puVar1 = &DAT_LandscapeState.trees[treeID].stageRelated1, *puVar1 = *puVar1 + (short)param_2,
     (short)DAT_LandscapeState.trees[treeID].stageRelated1 < 1)) {
    DAT_LandscapeState.trees[treeID].stageRelated1 = 0;
    DAT_LandscapeState.trees[treeID].zeroUpTo2 = 1;
    DAT_LandscapeState.trees[treeID].animationFrameIndex = 0;
    TileMapState::applyTreeBrushToLogicalLayer(&DAT_TileMapState,treeID,1);
    return 1;
  }
  return 0;
}


// ================= _HoldStrong::Map::LandscapeState::advanceTreeDecayState @ 004f3080 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::LandscapeState::advanceTreeDecayState(LandscapeState *this,int treeID,int param_2)

{
  short sVar1;
  
  if (DAT_LandscapeState.trees[treeID].uid == param_2) {
    sVar1 = DAT_LandscapeState.trees[treeID].treeAdultHoodStageRelatedVisual3;
    if (0 < sVar1) {
      DAT_LandscapeState.trees[treeID].treeAdultHoodStageRelatedVisual3 = sVar1 + -1;
    }
    if ((short)DAT_LandscapeState.trees[treeID].treeAdultHoodStageRelatedVisual3 < 1) {
      DAT_LandscapeState.trees[treeID].state = 3;
    }
    DAT_LandscapeState.trees[treeID].zeroUpTo2 = 2;
  }
  return;
}


// ================= _HoldStrong::Map::LandscapeState::findTree @ 004f3b90 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Map::LandscapeState::findTree
          (LandscapeState *this,int playerID,uint unitXPosition,uint unitYPosition)

{
  byte bVar1;
  ushort uVar2;
  BOOLEnum BVar3;
  int iVar4;
  uint uVar5;
  int iVar6;
  int iVar7;
  short *psVar8;
  int local_18;
  int local_14;
  int local_10;
  
  if (((unitXPosition < 400) && (unitYPosition < 400)) &&
     (*(char *)(unitYPosition * 400 + 0x21aec98 + unitXPosition) != '\0')) {
    uVar2 = DAT_TileMapState.PathConnectionLayer
            [DAT_ViewportRenderState.translationMatrix[unitYPosition].addXgetTile + unitXPosition];
    local_14 = 10000;
    local_10 = 0;
    if (0 < (short)uVar2) {
      local_18 = 1;
      if (1 < DAT_LandscapeState.maxTreeCount) {
        psVar8 = &DAT_LandscapeState.trees[1].state;
        do {
          if (((*(int *)(psVar8 + 0x1e) < 4) && (*psVar8 == 2)) &&
             (BVar3 = isTreeAdult(&DAT_LandscapeState,local_18,*(int *)(psVar8 + 4)), BVar3 != FALSE
             )) {
            bVar1 = DAT_TileMapState.HeightLayer[*(uint *)(psVar8 + 0x12)];
            iVar6 = 0;
            do {
              iVar7 = DAT_TileMapState.directionTranslationMatrix[psVar8[0x10]][iVar6] +
                      *(uint *)(psVar8 + 0x12);
              uVar5 = (uint)DAT_TileMapState.HeightLayer[iVar7];
              if (DAT_TileMapState.BuildingLayer[iVar7] != 0) {
                iVar4 = Buildings::BuildingsState::getBuildingHeightForBuildingID
                                  ((int)(short)DAT_TileMapState.BuildingLayer[iVar7]);
                uVar5 = uVar5 + iVar4;
              }
              if ((((int)(uint)bVar1 <= (int)(uVar5 + 0x10)) &&
                  ((int)(uVar5 - 0x10) <= (int)(uint)bVar1)) &&
                 (iVar7 = Navigation::PathFindingState::
                          calculateCanPlayerUnitsNavigateToAreaFromArea
                                    (&DAT_PathFindingState,playerID,(int)(short)uVar2,
                                     (int)(short)DAT_TileMapState.PathConnectionLayer[iVar7],0),
                 iVar7 != 0)) {
                if ((iVar6 < 8) &&
                   (Navigation::DirectionAlgorithmState::setAxisBasedDistanceResult
                              (&DAT_DirectionAlgorithmState,unitXPosition,unitYPosition,
                               (int)psVar8[0xf],(int)psVar8[0x10]),
                   DAT_DirectionAlgorithmState.distanceHigh < local_14)) {
                  local_14 = DAT_DirectionAlgorithmState.distanceHigh;
                  local_10 = local_18;
                }
                break;
              }
              iVar6 = iVar6 + 1;
            } while (iVar6 < 8);
          }
          local_18 = local_18 + 1;
          psVar8 = psVar8 + 0x4e;
        } while (local_18 < DAT_LandscapeState.maxTreeCount);
      }
      return local_10;
    }
  }
  return 0;
}


// ================= _HoldStrong::Map::TileMapState::placeTree @ 00515da0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::placeTree(TileMapState *this,uint x,uint y,undefined4 treeType)

{
  uint baseTile;
  uint uVar1;
  uint y_00;
  undefined4 uVar2;
  int iVar3;
  uint local_c;
  int local_8;
  int local_4;
  
  y_00 = y;
  if (((x < 400) && (y < 400)) && (*(char *)(y * 400 + 0x21aec98 + x) != '\0')) {
    iVar3 = 3;
    uVar2 = LandscapeState::mapUITreeTypeToLogicalTreeType(&DAT_LandscapeState,(int)(short)treeType)
    ;
    local_4 = LandscapeState::getValueFrom0UpTo3ForTreeTypeAndTreeStage
                        (&DAT_LandscapeState,uVar2,iVar3);
    baseTile = DAT_ViewportRenderState.translationMatrix[y_00].addXgetTile + x;
    local_8 = DAT_TerrainDefinedData.BrushSizeArray[local_4];
    if ((DAT_TileMapState.LogicLayer[baseTile] & 0x703e25b5U) == 0) {
      iVar3 = 0;
      local_c = y_00;
      y = baseTile;
      if (0 < local_8) {
        do {
          getTileForBrush(&DAT_TileMapState,1,iVar3,(int *)&y,(int *)&local_c,baseTile,y_00);
          uVar1 = DAT_TileMapState.LogicLayer[y];
          if ((uVar1 & 0x10) != 0) break;
          if ((uVar1 & 0x10100500) != 0) {
            return;
          }
          if ((char)uVar1 < '\0') {
            return;
          }
          if (DAT_TileMapState.OrganismLayer[y] != 0) {
            return;
          }
          iVar3 = iVar3 + 1;
        } while (iVar3 < local_8);
      }
      uVar2 = LandscapeState::mapUITreeTypeToLogicalTreeType
                        (&DAT_LandscapeState,(int)(short)treeType);
      iVar3 = LandscapeState::createTree(&DAT_LandscapeState,x,y_00,(int)(short)uVar2,local_4,0,0,3)
      ;
      DAT_TileMapState.LogicLayer[DAT_LandscapeState.trees[iVar3].tile] =
           DAT_TileMapState.LogicLayer[DAT_LandscapeState.trees[iVar3].tile] & 0xffffff7f;
      DAT_TileMapState.LogicLayer[DAT_LandscapeState.trees[iVar3].tile] =
           DAT_TileMapState.LogicLayer[DAT_LandscapeState.trees[iVar3].tile] | 0x1000;
      DAT_TileMapState.OrganismLayer[DAT_LandscapeState.trees[iVar3].tile] = (ushort)iVar3;
      applyTreeBrushToLogicalLayer(&DAT_TileMapState,iVar3,0);
      Navigation::PathFindingState::updatePathLinkagesInAllEightDirections
                (&DAT_PathFindingState,(int)(short)DAT_LandscapeState.trees[iVar3].yPosition,
                 DAT_LandscapeState.trees[iVar3].tile);
      DAT_PathFindingState.toggleUpdateSeparateAreaTileMap = 1;
    }
  }
  return;
}


