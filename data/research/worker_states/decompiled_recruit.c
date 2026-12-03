
// ================= _HoldStrong::Map::Units::UnitsState::euroRecruit @ 0052e960 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Map::Units::UnitsState::euroRecruit
          (UnitsState *this,int unitType,undefined4 playersBarracksID,int playerID,int param_4)

{
  int *piVar1;
  UnitStateShort UVar2;
  ResourceType resourceType;
  ResourceType resourceType_00;
  ResourceType resourceType_01;
  int iVar3;
  ResourceType RVar4;
  UnitStateUnion *pUVar5;
  int unitID;
  ResourceTypeInt _unitCost;
  
                    /* archer is unittype 0x16 */
  DAT_UnitsState.DAT_EuroUnitAcquisitionFailReason = 0;
  _unitCost = DAT_TroopDefinedData.MarketResourceCycleArray[unitType + -1];
  resourceType = DAT_UnitPropertiesDefinedData.DAT_MELEE_DAMAGE[0x4e][unitType * 4 + 0x49];
                    /* fixme: always 0 strange */
  resourceType_00 = DAT_UnitPropertiesDefinedData.DAT_MELEE_DAMAGE[0x4e][unitType * 4 + 0x4a];
                    /* bug: if unitType was 0, then it became -0x16, which results in requiring wood
                       for creating this unit. This is nonsensical. It is wood because it will
                       access memory DAT_MELEE_DAMAGE_MATRIX[78][72], which happens to be 2 */
  resourceType_01 = DAT_UnitPropertiesDefinedData.DAT_MELEE_DAMAGE[0x4e][unitType * 4 + 0x48];
  iVar3 = DAT_UnitPropertiesDefinedData.DAT_MELEE_DAMAGE[0x4e][unitType * 4 + 0x4b];
  if ((DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) &&
     (DAT_GameSynchronyState.skirmishTroopsCostGold == 0)) {
    _unitCost = 0;
  }
  if (DAT_GameState.playerDataArray[playerID].currentResources[0xf] < (int)_unitCost) {
    DAT_UnitsState.DAT_EuroUnitAcquisitionFailReason = 1;
                    /* if we do not have the gold resources */
    return 0;
  }
  if ((0 < DAT_GameState.playerDataArray[playerID].currentResources[resourceType_01]) ||
     (RVar4 = resourceType_01, (int)resourceType_01 < 1)) {
    if ((DAT_GameState.playerDataArray[playerID].currentResources[resourceType] < 1) &&
       (0 < (int)resourceType)) {
      DAT_UnitsState.DAT_EuroUnitAcquisitionFailReason = 2;
      DAT_UnitsState.DAT_EuroUnitRequiredResource = resourceType;
                    /* if we do not own the required armor */
      return 0;
    }
    if ((0 < DAT_GameState.playerDataArray[playerID].currentResources[resourceType_00]) ||
       (RVar4 = resourceType_00, (int)resourceType_00 < 1)) {
      if (iVar3 == -1) {
        Game::GameStateStructures::recountStablesAndHorses(&DAT_GameState);
        if (DAT_GameState.playerDataArray[playerID].availableHorses < 1) {
          DAT_UnitsState.DAT_EuroUnitAcquisitionFailReason = 4;
          return 0;
        }
      }
      unitID = 1;
      if (1 < (int)DAT_UnitsState.maxUnitCount) {
        pUVar5 = &DAT_UnitsState.units[1].state;
        do {
          if ((((pUVar5[-0x119].generic == UT_PEASANT) &&
               ((short)pUVar5[-0x115].generic == playerID)) && (pUVar5[-0x10].generic == 0)) &&
             (pUVar5[-0x11a].generic == ULS_NORMAL)) {
            UVar2 = pUVar5->generic;
            if ((((UVar2 != US_RELOAD_WEAPONUnk) && (UVar2 != US_AIM_WEAPONUnk)) &&
                ((UVar2 != US_JESTER_ROAM_TO && (UVar2 != US_MELEE_ATTACK)))) &&
               ((UVar2 != US_DETERMINE_NEXT_STATEUnk || (pUVar5[0x59].generic == 0)))) {
              if (param_4 != 0) {
                return 1;
              }
              DAT_UnitsState.units[unitID].unitTypeToChangeInto = (UnitTypeShort)unitType;
              DAT_UnitsState.units[unitID].engineerManningSiegeStateRef_checkType = 1;
              DAT_UnitsState.units[unitID].isDisappearingUnk = 1;
              DAT_UnitsState.units[unitID].state_2 = 0;
              DAT_UnitsState.units[unitID].state.generic = US_JESTER_ROAM_TO;
              DAT_UnitsState.units[unitID].disappearFadeAlphaCountdown = 0;
              DAT_UnitsState.units[unitID].cachedState = US_DETERMINE_NEXT_STATEUnk;
              piVar1 = DAT_GameState.playerDataArray[playerID].currentResources + 0xf;
              *piVar1 = *piVar1 - _unitCost;
              Buildings::BuildingsState::processResourceLoss
                        (&DAT_BuildingsState,playerID,resourceType_01,1,0);
              Buildings::BuildingsState::processResourceLoss
                        (&DAT_BuildingsState,playerID,resourceType,1,0);
              Buildings::BuildingsState::processResourceLoss
                        (&DAT_BuildingsState,playerID,resourceType_00,1,0);
              if (iVar3 == -1) {
                iVar3 = Game::GameStateStructures::linkageBetweenHorseUnitAndStableUnk
                                  (&DAT_GameState,playerID,unitID);
                DAT_UnitsState.units[unitID].horseOriginStablesBuildingIndexUnk = (short)iVar3;
                *(int *)&DAT_UnitsState.units[unitID].horseOriginStableIDUnk =
                     DAT_BuildingsState.buildings[iVar3].uid;
              }
              piVar1 = DAT_GameSynchronyState.finalResults.finalTroopsProduced + playerID;
              *piVar1 = *piVar1 + 1;
              TribesState::aiAssignNewUnitToTribe(&DAT_TribesState,playerID,unitType,unitID);
              return unitID;
            }
          }
          unitID = unitID + 1;
                    /* 0x248 = 584, which is half of 1168. basically: go to next unit */
          pUVar5 = pUVar5 + 0x248;
        } while (unitID < (int)DAT_UnitsState.maxUnitCount);
      }
      DAT_UnitsState.DAT_EuroUnitAcquisitionFailReason = 3;
                    /* units not allowed? over max amount units? */
      return 0;
    }
  }
  DAT_UnitsState.DAT_EuroUnitAcquisitionFailReason = 2;
  DAT_UnitsState.DAT_EuroUnitRequiredResource = RVar4;
                    /* we don't own the weapon required */
  return 0;
}


// ================= _HoldStrong::Map::Units::UnitsState::nonEuroRecruit @ 0052ec10 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Map::Units::UnitsState::nonEuroRecruit
          (UnitsState *this,UnitType unitType,undefined4 recruitmentBuilding,int playerID,
          int param_4)

{
  int *piVar1;
  UnitStateShort UVar2;
  UnitStateUnion *pUVar3;
  int iVar4;
  int unitID;
  
  DAT_UnitsState.DAT_EuroUnitAcquisitionFailReason = 0;
  if (unitType == UT_E_ENGINEER) {
    iVar4 = 0x1e;
  }
  else {
                    /* is not engineer
                       is tunneler */
    if (unitType == UT_TUNNELER) {
      iVar4 = 0x1e;
    }
    else {
                    /* is ladderman */
      if (unitType == UT_E_LADDER) {
        iVar4 = 4;
      }
      else {
                    /* is monk */
        if (unitType == UT_E_MONK) {
          iVar4 = 10;
        }
        else {
                    /* is arabian archer */
          if (unitType == UT_A_ARCHER) {
            iVar4 = 0x4b;
          }
          else {
                    /* is slave */
            if (unitType == UT_A_SLAVE) {
              iVar4 = 5;
            }
            else {
                    /* is slinger */
              if (unitType == UT_A_SLINGER) {
                iVar4 = 0xc;
              }
              else {
                    /* is assassin */
                if (unitType == UT_A_ASSASSIN) {
                  iVar4 = 0x3c;
                }
                else {
                    /* is horse archer */
                  if (unitType == UT_A_HARCHER) {
                    iVar4 = 0x50;
                  }
                  else {
                    /* is arabian swordsman */
                    if (unitType == UT_A_SWORDSMAN) {
                      iVar4 = 0x50;
                    }
                    else {
                    /* is not firethrower */
                      if (unitType != UT_A_FIRETHROWER) {
                        return 0;
                      }
                      iVar4 = 100;
                    }
                  }
                }
              }
            }
          }
        }
      }
    }
  }
  piVar1 = DAT_GameState.playerDataArray[playerID].currentResources + 0xf;
                    /* Check if player has enough gold, then convert peasant to new unit */
  if (DAT_GameState.playerDataArray[playerID].currentResources[0xf] < iVar4) {
    DAT_UnitsState.DAT_EuroUnitAcquisitionFailReason = 1;
    return 0;
  }
  unitID = 1;
  if (1 < (int)DAT_UnitsState.maxUnitCount) {
    pUVar3 = &DAT_UnitsState.units[1].state;
    do {
      if (((((pUVar3[-0x119].generic == UT_PEASANT) && ((short)pUVar3[-0x115].generic == playerID))
           && (pUVar3[-0x10].generic == 0)) &&
          ((pUVar3[-0x11a].generic == ULS_NORMAL &&
           (UVar2 = pUVar3->generic, UVar2 != US_RELOAD_WEAPONUnk)))) &&
         ((UVar2 != US_AIM_WEAPONUnk && ((UVar2 != US_JESTER_ROAM_TO && (UVar2 != US_MELEE_ATTACK)))
          ))) {
        if (param_4 != 0) {
          return 1;
        }
        DAT_UnitsState.units[unitID].unitTypeToChangeInto = (UnitTypeShort)unitType;
        DAT_UnitsState.units[unitID].state_2 = 0;
        DAT_UnitsState.units[unitID].state.generic = US_JESTER_ROAM_TO;
        DAT_UnitsState.units[unitID].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[unitID].engineerManningSiegeStateRef_checkType = 1;
        DAT_UnitsState.units[unitID].cachedState = US_DETERMINE_NEXT_STATEUnk;
        DAT_UnitsState.units[unitID].isDisappearingUnk = 1;
        DAT_UnitsState.units[unitID].workplaceBuildingID_1 = (short)recruitmentBuilding;
        DAT_UnitsState.units[unitID].resourceToDeposit = 0;
        *piVar1 = *piVar1 - iVar4;
        piVar1 = DAT_GameSynchronyState.finalResults.finalTroopsProduced + playerID;
        *piVar1 = *piVar1 + 1;
        TribesState::aiAssignNewUnitToTribe(&DAT_TribesState,playerID,unitType,unitID);
        return unitID;
      }
      unitID = unitID + 1;
      pUVar3 = pUVar3 + 0x248;
    } while (unitID < (int)DAT_UnitsState.maxUnitCount);
  }
  DAT_UnitsState.DAT_EuroUnitAcquisitionFailReason = 3;
  return 0;
}

