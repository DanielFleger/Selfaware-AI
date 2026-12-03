
// ================= _HoldStrong::Map::Buildings::BuildingsState::getPriceForDisbandedUnitType @ 0040c800 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Buildings::BuildingsState::getPriceForDisbandedUnitType
          (BuildingsState *this,UnitType unitType,int *outPrice)

{
  switch(unitType) {
  case UT_TUNNELER:
  case UT_E_XBOW:
    *outPrice = 0x14;
    return;
  case UT_E_ARCHER:
    *outPrice = 0xc;
    return;
  case UT_E_SPEAR:
    *outPrice = 8;
    return;
  case UT_E_PIKE:
    *outPrice = 0x14;
    return;
  case UT_E_MACE:
    *outPrice = 0x14;
    return;
  case UT_E_SWORD:
    *outPrice = 0x28;
    return;
  case UT_E_KNIGHT:
    *outPrice = 0x28;
    return;
  case UT_E_LADDER:
    *outPrice = 1;
    return;
  case UT_E_ENGINEER:
    *outPrice = 0x1e;
    return;
  case UT_E_MONK:
    *outPrice = 10;
    return;
  case UT_S_CATAPULT:
    *outPrice = DAT_BuildingsState.buildingCosts[0x50].requiredGold;
    return;
  case UT_S_TREBUCHET:
    *outPrice = DAT_BuildingsState.buildingCosts[0x51].requiredGold;
    return;
  case UT_S_MANGONEL:
    *outPrice = DAT_BuildingsState.buildingCosts[0x56].requiredGold;
    return;
  case UT_S_TOWER:
    *outPrice = DAT_BuildingsState.buildingCosts[0x52].requiredGold;
    return;
  case UT_S_BATTERINGRAM:
    *outPrice = DAT_BuildingsState.buildingCosts[0x53].requiredGold;
    break;
  case UT_S_SHIELD:
    *outPrice = DAT_BuildingsState.buildingCosts[0x54].requiredGold;
    return;
  case UT_S_BALLISTA:
    *outPrice = DAT_BuildingsState.buildingCosts[0x57].requiredGold;
    return;
  case UT_S_FBALLISTA:
    *outPrice = DAT_BuildingsState.buildingCosts[0x36].requiredGold;
    return;
  }
  return;
}


// ================= _HoldStrong::Global::PlaceUnit @ 004381d0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::PlaceUnit(void)

{
  dword tribeID;
  int iVar1;
  int iVar2;
  int iVar3;
  UnitType unitType;
  GmID gmID;
  bool bVar4;
  GmID local_1c;
  uint local_18;
  int local_10;
  GmID local_8;
  int local_4;
  
  if (((DAT_TileMapState.DAT_ClickedTileX < 400) && (DAT_TileMapState.DAT_ClickedTileY < 400)) &&
     (*(char *)(DAT_TileMapState.DAT_ClickedTileY * 400 + 0x21aec98 +
               DAT_TileMapState.DAT_ClickedTileX) != '\0')) {
    iVar1 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.DAT_ClickedTileY].addXgetTile
            + DAT_TileMapState.DAT_ClickedTileX;
    iVar3 = -1;
    iVar2 = -1;
    unitType = 0xffffffff;
    local_10 = 1;
    bVar4 = true;
    local_18 = 0x40501481;
    switch(DAT_TileMapState.currentMapperCommand) {
    case M_MAPPER_PEOPLE_ARCHERS:
      gmID = GID_BODY_ARCHER;
      iVar2 = 3;
      unitType = UT_E_ARCHER;
      break;
    case M_MAPPER_PEOPLE_SPEARMEN:
      gmID = GID_BODY_SPEARMAN;
      iVar2 = 5;
      unitType = UT_E_SPEAR;
      break;
    case M_MAPPER_PEOPLE_PIKEMEN:
      gmID = GID_BODY_PIKEMAN;
      iVar2 = 6;
      unitType = UT_E_PIKE;
      break;
    case M_MAPPER_PEOPLE_MACEMEN:
      gmID = GID_BODY_MACEMAN;
      iVar2 = 9;
      unitType = UT_E_MACE;
      break;
    case M_MAPPER_PEOPLE_XBOWMEN:
      gmID = GID_BODY_CROSSBOWMAN;
      iVar2 = 7;
      unitType = UT_E_XBOW;
      break;
    case M_MAPPER_PEOPLE_SWORDSMEN:
      gmID = GID_BODY_SWORDSMAN;
      iVar2 = 8;
      unitType = UT_E_SWORD;
      break;
    case M_MAPPER_PEOPLE_KNIGHTS:
      gmID = GID_BODY_KNIGHT;
      local_1c = GID_BODY_KNIGHT_TOP;
      iVar2 = 10;
      unitType = UT_E_KNIGHT;
      iVar3 = 1;
      local_18 = 0x50501581;
      break;
    case M_MAPPER_PEOPLE_LADDERMEN:
      gmID = GID_BODY_LADDER_BEARER;
      iVar2 = 4;
      unitType = UT_E_LADDER;
      break;
    case M_MAPPER_PEOPLE_ENGINEERS:
      gmID = GID_BODY_SIEGE_ENGINEER;
      iVar2 = 0xb;
      unitType = UT_E_ENGINEER;
      break;
    case M_MAPPER_PEOPLE_ENGINEERS_POTS:
      gmID = GID_BODY_SIEGE_ENGINEER;
      iVar2 = 0xb;
      unitType = UT_E_ENGINEER;
      local_10 = 0x275;
      break;
    case M_MAPPER_PEOPLE_MONKS:
      gmID = GID_BODY_FIGHTING_MONK;
      iVar2 = 0xc;
      unitType = UT_E_MONK;
      break;
    case M_MAPPER_PEOPLE_CATAPULTS:
      gmID = GID_BODY_CATAPULT;
      local_1c = GID_BODY_CATAPULT;
      unitType = UT_S_CATAPULT;
      iVar3 = 0xe1;
      local_18 = 0x50501581;
      break;
    case M_MAPPER_PEOPLE_TREBUCHETS:
      gmID = GID_BODY_TREBUTCHET;
      local_1c = GID_BODY_TREBUTCHET;
      unitType = UT_S_TREBUCHET;
      iVar3 = 9;
      local_18 = 0x50501581;
      break;
    case M_MAPPER_PEOPLE_BATTERING_RAMS:
      gmID = GID_BODY_BATTERING_RAM;
      local_1c = GID_BODY_BATTERING_RAM;
      iVar3 = 0x4d;
      unitType = UT_S_BATTERINGRAM;
      local_18 = 0x50501581;
      break;
    case M_MAPPER_PEOPLE_SIEGE_TOWERS:
      gmID = GID_BODY_SIEGE_TOWER;
      local_1c = GID_BODY_SIEGE_TOWER;
      iVar3 = 9;
      unitType = UT_S_TOWER;
      local_18 = 0x50501581;
      break;
    case M_MAPPER_PEOPLE_PORTABLE_SHIELDS:
      gmID = GID_BODY_SHIELD;
      unitType = UT_S_SHIELD;
      local_18 = 0x50501581;
      break;
    case M_MAPPER_PEOPLE_TUNNELERS:
      gmID = GID_BODY_TUNNELOR;
      iVar2 = 2;
      unitType = UT_TUNNELER;
      break;
    default:
      gmID = local_8;
      break;
    case M_MAPPER_PEOPLE_ARAB_BOW:
      gmID = GID_BODY_ARAB_SHORTBOW;
      iVar2 = 0x19;
      unitType = UT_A_ARCHER;
      break;
    case M_MAPPER_PEOPLE_ARAB_SLAVE:
      gmID = GID_BODY_ARAB_SLAVE;
      iVar2 = 0x1a;
      unitType = UT_A_SLAVE;
      break;
    case M_MAPPER_PEOPLE_ARAB_SLINGER:
      gmID = GID_BODY_ARAB_SLINGER;
      iVar2 = 0x1b;
      unitType = UT_A_SLINGER;
      break;
    case M_MAPPER_PEOPLE_ARAB_ASSASIN:
      gmID = GID_BODY_ARAB_ASSASIN;
      iVar2 = 0x1c;
      unitType = UT_A_ASSASSIN;
      break;
    case M_MAPPER_PEOPLE_ARAB_HORSEMAN:
      gmID = GID_BODY_HORSE_ARCHER;
      iVar2 = 0x1d;
      local_1c = GID_BODY_HORSE_ARCHER_TOP;
      unitType = UT_A_HARCHER;
      iVar3 = 1;
      break;
    case M_MAPPER_PEOPLE_ARAB_SWORDSMAN:
      gmID = GID_BODY_ARAB_SWORDSMAN;
      iVar2 = 0x1e;
      unitType = UT_A_SWORDSMAN;
      break;
    case M_MAPPER_PEOPLE_ARAB_GRENADIER:
      gmID = GID_BODY_ARAB_GRENADIER;
      iVar2 = 0x1f;
      unitType = UT_A_FIRETHROWER;
      break;
    case M_MAPPER_PEOPLE_ARAB_BALLISTA:
      gmID = GID_BODY_ARAB_BALLISTA;
      local_1c = GID_BODY_ARAB_BALLISTA;
      iVar3 = 0xa9;
      iVar2 = 0x18;
      unitType = UT_S_FBALLISTA;
      local_18 = 0x50501581;
    }
    if ((DAT_GameCore.gameMode_2 == GM_SIEGE_THAT) &&
       (Map::Buildings::BuildingsState::getBuildingCost
                  (&DAT_BuildingsState,DAT_TileMapState.currentMapperCommand,&local_4,
                   (int *)&local_8),
       DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].startResources[0xf]
       < (int)local_8)) {
      bVar4 = false;
    }
    if (DAT_MouseState.draggingStopped == FALSE) {
      if (((DAT_TileMapState.LogicLayer[iVar1] & local_18) == 0) && (bVar4)) {
        if (gmID == GID_BODY_SIEGE_TOWER) {
          if (0 < iVar3) {
            Rendering::ViewportRenderState::createFloatingLayerElement
                      (&DAT_ViewportRenderState,local_1c,iVar3,0,0x47,iVar1,0x1d);
          }
          Rendering::ViewportRenderState::createFloatingLayerElement
                    (&DAT_ViewportRenderState,GID_BODY_SIEGE_TOWER,local_10,0,0,iVar1,0x1d);
          return;
        }
        if (0 < iVar3) {
          Rendering::ViewportRenderState::createFloatingLayerElement
                    (&DAT_ViewportRenderState,local_1c,iVar3,0,0,iVar1,0xd);
        }
        Rendering::ViewportRenderState::createFloatingLayerElement
                  (&DAT_ViewportRenderState,gmID,local_10,0,0,iVar1,0xd);
        return;
      }
      if (gmID == GID_BODY_SIEGE_TOWER) {
        if (0 < iVar3) {
          Rendering::ViewportRenderState::createFloatingLayerElement
                    (&DAT_ViewportRenderState,local_1c,iVar3,0,0x47,iVar1,0x18001d);
        }
        Rendering::ViewportRenderState::createFloatingLayerElement
                  (&DAT_ViewportRenderState,GID_BODY_SIEGE_TOWER,local_10,0,0,iVar1,0x18001d);
        return;
      }
      if (0 < iVar3) {
        Rendering::ViewportRenderState::createFloatingLayerElement
                  (&DAT_ViewportRenderState,local_1c,iVar3,0,0,iVar1,0x18000d);
      }
      Rendering::ViewportRenderState::createFloatingLayerElement
                (&DAT_ViewportRenderState,gmID,local_10,0,0,iVar1,0x18000d);
      return;
    }
    if (((DAT_TileMapState.LogicLayer[iVar1] & local_18) == 0) && (bVar4)) {
      if (DAT_GameCore.gameMode_2 == GM_SIEGE_THAT) {
        Map::Buildings::BuildingsState::getBuildingCost
                  (&DAT_BuildingsState,DAT_TileMapState.currentMapperCommand,&local_4,
                   (int *)&local_8);
        Map::Buildings::BuildingsState::processResourceLoss
                  (&DAT_BuildingsState,DAT_GameSynchronyState.currentPlayerSlotID,RT_GOLD,local_8,0)
        ;
      }
      if (iVar2 < 0) {
        Map::Units::UnitsState::spawnUnit
                  (&DAT_UnitsState,DAT_GameSynchronyState.currentPlayerSlotID,
                   DAT_GameSynchronyState.currentPlayerSlotID,DAT_TileMapState.DAT_ClickedTileX * 8,
                   DAT_TileMapState.DAT_ClickedTileY * 8,(uint)DAT_TileMapState.HeightLayer[iVar1],
                   unitType);
      }
      else {
        tribeID = Map::Units::TribesState::spawnUnitsIntoNewTribe
                            (&DAT_TribesState,0xffffffff,iVar2,DAT_TileMapState.DAT_ClickedTileX,
                             DAT_TileMapState.DAT_ClickedTileY,
                             DAT_GameSynchronyState.currentPlayerSlotID,unitType,0,
                             DAT_TileMapState.field105_0x5548ec,0);
        bVar4 = DAT_TileMapState.currentMapperCommand == M_MAPPER_PEOPLE_ENGINEERS_POTS;
        DAT_TribesState.tribes[tribeID].tribeBehaviorType = STBT_1;
        DAT_TribesState.tribes[tribeID].field64_0x204 = 1;
        if ((bVar4) && (iVar3 = 0, 0 < DAT_TileMapState.field105_0x5548ec)) {
          do {
            iVar1 = Map::Units::TribesState::getUnitIDForIndexInTribe
                              (&DAT_TribesState,tribeID,iVar3);
            iVar2 = DAT_TileMapState.field105_0x5548ec;
            iVar3 = iVar3 + 1;
            DAT_UnitsState.units[iVar1].resourceToDeposit = 1;
          } while (iVar3 < iVar2);
          return;
        }
      }
    }
  }
  return;
}


// ================= _HoldStrong::UI::MenuItemRenderFunction_BuildingAndStatusMenu_BarracksWeaponAvailability @ 004649d0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __cdecl
_HoldStrong::UI::MenuItemRenderFunction_BuildingAndStatusMenu_BarracksWeaponAvailability
          (int param_1,...)

{
  short sVar1;
  bool bVar2;
  int iVar3;
  eGM *extraout_ECX;
  eGM *extraout_ECX_00;
  eGM *extraout_ECX_01;
  eGM *extraout_ECX_02;
  eGM *extraout_ECX_03;
  eGM *extraout_ECX_04;
  bool bVar4;
  bool bVar5;
  bool bVar6;
  int iVar7;
  int iVar8;
  
  bVar2 = false;
  if (param_1 == -1) {
    if ((DAT_EnoughGoldForRequestedUnit == FALSE) ||
       (DAT_GameState.mapAndTime.euroRecruitableCopy_index_6_c == 0)) {
      DAT_ButtonCurrentlyInteracting = FALSE;
    }
    else {
      DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_SCREEN_MENU;
      if (DAT_00df3350 < 0) {
LAB_00464ad9:
        if (DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
            availableHorses == 0) {
          DAT_ButtonCurrentlyInteracting = FALSE;
          iVar7 = DAT_ButtonX;
          iVar8 = DAT_ButtonY;
          iVar3 = Rendering::ButtonGmData::getPictureNumberInGm(0);
          Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,*extraout_ECX_01,iVar3 + 9,iVar7,iVar8);
        }
        else {
          iVar7 = DAT_ButtonX;
          iVar8 = DAT_ButtonY;
          iVar3 = Rendering::ButtonGmData::getPictureNumberInGm(DAT_ButtonCurrentlyInteracting);
          Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,*extraout_ECX_00,iVar3,iVar7,iVar8);
          Text::TextManager::renderNumberToScreen2
                    (&DAT_TextManagerObject,
                     (int)DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                          availableHorses,DAT_ButtonX + 8,DAT_ButtonY + 0x28,TTA_LEFT,0,0x12,FALSE,0
                    );
        }
      }
      else {
        bVar4 = DAT_UnitPropertiesDefinedData.DAT_EuroUnitResourceCosts[DAT_00df3350][0] == -1;
        bVar5 = DAT_UnitPropertiesDefinedData.DAT_EuroUnitResourceCosts[DAT_00df3350][1] == -1;
        bVar6 = DAT_UnitPropertiesDefinedData.DAT_EuroUnitResourceCosts[DAT_00df3350][2] == -1;
        bVar2 = bVar6 || (bVar5 || bVar4);
        if (DAT_UnitPropertiesDefinedData.DAT_EuroUnitResourceCosts[DAT_00df3350][3] == -1) {
          bVar2 = true;
        }
        else if (!bVar6 && (!bVar5 && !bVar4)) goto LAB_00464ad9;
        iVar7 = DAT_ButtonX;
        iVar8 = DAT_ButtonY;
        iVar3 = Rendering::ButtonGmData::getPictureNumberInGm(DAT_ButtonCurrentlyInteracting);
        Rendering::TextureRenderCore::renderGM
                  (&DAT_TextureRenderCoreObject,*extraout_ECX,iVar3 + 0x11f,iVar7,iVar8);
        sVar1 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                availableHorses;
        if (sVar1 != 0) {
          Text::TextManager::renderNumberToScreen2
                    (&DAT_TextManagerObject,(int)sVar1,DAT_ButtonX + 8,DAT_ButtonY + 0x28,TTA_LEFT,0
                     ,0x12,FALSE,0);
        }
      }
      DAT_CurrentButtonPictureInGm =
           DAT_UIButtonDefinedData.DAT_ButtonGmDataArray[DAT_CurrentButtonGmDataIndex].
           pictureInGm_0x4;
      DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_MAP_GAME;
    }
  }
  if ((DAT_EnoughGoldForRequestedUnit == FALSE) ||
     (DAT_GameState.mapAndTime.euroRecruitable[param_1 + -10] == 0)) {
    DAT_ButtonCurrentlyInteracting = FALSE;
    return;
  }
  DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_SCREEN_MENU;
  if (DAT_00df3350 < 0) {
LAB_00464c0f:
    if (!bVar2) {
      if (DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].currentResources
          [param_1] == 0) {
        DAT_ButtonCurrentlyInteracting = FALSE;
        iVar7 = DAT_ButtonX;
        iVar8 = DAT_ButtonY;
        iVar3 = Rendering::ButtonGmData::getPictureNumberInGm(0);
        Rendering::TextureRenderCore::renderGM
                  (&DAT_TextureRenderCoreObject,*extraout_ECX_04,iVar3 + 9,iVar7,iVar8);
      }
      else {
        iVar7 = DAT_ButtonX;
        iVar8 = DAT_ButtonY;
        iVar3 = Rendering::ButtonGmData::getPictureNumberInGm(DAT_ButtonCurrentlyInteracting);
        Rendering::TextureRenderCore::renderGM
                  (&DAT_TextureRenderCoreObject,*extraout_ECX_03,iVar3,iVar7,iVar8);
        Text::TextManager::renderNumberToScreen2
                  (&DAT_TextManagerObject,
                   DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                   currentResources[param_1],DAT_ButtonX + 8,DAT_ButtonY + 0x28,TTA_LEFT,0,0x12,
                   FALSE,0);
      }
      goto LAB_00464d4f;
    }
  }
  else {
    if (DAT_UnitPropertiesDefinedData.DAT_EuroUnitResourceCosts[DAT_00df3350][0] == param_1) {
      bVar2 = true;
    }
    if (DAT_UnitPropertiesDefinedData.DAT_EuroUnitResourceCosts[DAT_00df3350][1] == param_1) {
      bVar2 = true;
    }
    if (DAT_UnitPropertiesDefinedData.DAT_EuroUnitResourceCosts[DAT_00df3350][2] != param_1)
    goto LAB_00464c0f;
  }
  iVar7 = DAT_ButtonX;
  iVar8 = DAT_ButtonY;
  iVar3 = Rendering::ButtonGmData::getPictureNumberInGm(DAT_ButtonCurrentlyInteracting);
  Rendering::TextureRenderCore::renderGM
            (&DAT_TextureRenderCoreObject,*extraout_ECX_02,iVar3 + 0x11f,iVar7,iVar8);
  iVar7 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].currentResources
          [param_1];
  if (iVar7 != 0) {
    Text::TextManager::renderNumberToScreen2
              (&DAT_TextManagerObject,iVar7,DAT_ButtonX + 8,DAT_ButtonY + 0x28,TTA_LEFT,0,0x12,FALSE
               ,0);
  }
LAB_00464d4f:
  DAT_CurrentButtonPictureInGm =
       DAT_UIButtonDefinedData.DAT_ButtonGmDataArray[DAT_CurrentButtonGmDataIndex].pictureInGm_0x4;
  DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_MAP_GAME;
  return;
}


// ================= _HoldStrong::Global::ProcessRecruitUnit @ 00464ef0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __cdecl
_HoldStrong::Global::ProcessRecruitUnit(int playerID,int unitType,undefined4 recruitmentBuildingID)

{
  if (DAT_GameState.playerDataArray[playerID].count_2 +
      DAT_GameState.playerDataArray[playerID].armySize < DAT_GameState.mapAndTime.armySizeLimit) {
    if (unitType == 0x1e) {
      Map::Units::UnitsState::nonEuroRecruit
                (&DAT_UnitsState,UT_E_ENGINEER,
                 DAT_GameState.playerDataArray[playerID].engineersGuild.id,playerID,0);
      return;
    }
    if (unitType == 5) {
      Map::Units::UnitsState::nonEuroRecruit
                (&DAT_UnitsState,UT_TUNNELER,
                 DAT_GameState.playerDataArray[playerID].tunnelersGuild.id,playerID,0);
      return;
    }
    if (unitType == 0x1d) {
      Map::Units::UnitsState::nonEuroRecruit
                (&DAT_UnitsState,UT_E_LADDER,
                 DAT_GameState.playerDataArray[playerID].engineersGuild.id,playerID,0);
      return;
    }
    if (unitType == 0x25) {
                    /* monk */
      Map::Units::UnitsState::nonEuroRecruit
                (&DAT_UnitsState,UT_E_MONK,recruitmentBuildingID,playerID,0);
      return;
    }
    if (unitType == 0x46) {
      Map::Units::UnitsState::nonEuroRecruit
                (&DAT_UnitsState,UT_A_ARCHER,
                 DAT_GameState.playerDataArray[playerID].mercenaryPost.id,playerID,0);
      return;
    }
    if (unitType == 0x47) {
      Map::Units::UnitsState::nonEuroRecruit
                (&DAT_UnitsState,UT_A_SLAVE,DAT_GameState.playerDataArray[playerID].mercenaryPost.id
                 ,playerID,0);
      return;
    }
    if (unitType == 0x48) {
      Map::Units::UnitsState::nonEuroRecruit
                (&DAT_UnitsState,UT_A_SLINGER,
                 DAT_GameState.playerDataArray[playerID].mercenaryPost.id,playerID,0);
      return;
    }
    if (unitType == 0x49) {
      Map::Units::UnitsState::nonEuroRecruit
                (&DAT_UnitsState,UT_A_ASSASSIN,
                 DAT_GameState.playerDataArray[playerID].mercenaryPost.id,playerID,0);
      return;
    }
    if (unitType == 0x4a) {
      Map::Units::UnitsState::nonEuroRecruit
                (&DAT_UnitsState,UT_A_HARCHER,
                 DAT_GameState.playerDataArray[playerID].mercenaryPost.id,playerID,0);
      return;
    }
    if (unitType == 0x4b) {
      Map::Units::UnitsState::nonEuroRecruit
                (&DAT_UnitsState,UT_A_SWORDSMAN,
                 DAT_GameState.playerDataArray[playerID].mercenaryPost.id,playerID,0);
      return;
    }
    if (unitType == 0x4c) {
      Map::Units::UnitsState::nonEuroRecruit
                (&DAT_UnitsState,UT_A_FIRETHROWER,
                 DAT_GameState.playerDataArray[playerID].mercenaryPost.id,playerID,0);
      return;
    }
    Map::Units::UnitsState::euroRecruit
              (&DAT_UnitsState,unitType,DAT_GameState.playerDataArray[playerID].barracks.id,playerID
               ,0);
  }
  return;
}


// ================= _HoldStrong::UI::BottomLeftTextDisplayState::renderCurrentlyDisplayedTextConstructionCost @ 004f4f60 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::UI::BottomLeftTextDisplayState::renderCurrentlyDisplayedTextConstructionCost
          (BottomLeftTextDisplayState *this,int param_1)

{
  int extraout_EAX;
  int extraout_EAX_00;
  uint uVar1;
  int iVar2;
  int iVar3;
  int integer;
  int iVar4;
  int _requiredPitch;
  int _requiredGold;
  int local_4;
  
  iVar2 = DAT_BuildingsState.INT_SelectedBuildingStoneRepairCost;
  iVar4 = DAT_BuildingsState.INT_SelectedBuildingStoneWoodCost;
  if ((param_1 == 0) && (DAT_GameCore.currentMenuViewType == MVT_BUILDING_AND_STATUS_MENU)) {
    if (DAT_GameCore.activeMenuTab.tabType == BASMTT_BARRACKS_OR_MPMENU_MODEM) {
      return;
    }
    if (DAT_GameCore.activeMenuTab.tabType == BASMTT_MERCENARYPOST) {
      return;
    }
  }
  if (DAT_BottomLeftTextDisplayState.currentlyDisplayedTextIsDisplayedUnk == 0) {
    return;
  }
  if ((((DAT_BottomLeftTextDisplayState.currentlyDisplayedTextIsDisplayedUnk != 6) &&
       (DAT_BottomLeftTextDisplayState.currentlyDisplayedTextIsDisplayedUnk != 0xc)) &&
      (DAT_BottomLeftTextDisplayState.currentlyDisplayedTextIsDisplayedUnk != 7)) &&
     (DAT_BottomLeftTextDisplayState.currentlyDisplayedTextIsDisplayedUnk != 0xd)) {
    DAT_ButtonX = DAT_ButtonX + DAT_ViewportRenderState.viewportState.currentCameraOffsetX;
    DAT_ButtonY = DAT_ButtonY + DAT_ViewportRenderState.viewportState.currentCameraOffsetY;
    DAT_TextManagerObject.textSurfaceTarget = RT_MAP_GAME;
  }
  if ((DAT_GameCore.currentMenuViewType == MVT_BUILD_MENU) &&
     (DAT_GameCore.activeMenuTab.tabType == BASMTT_SIEGETENT_BATTERINGRAM)) {
    DAT_ButtonX = DAT_ButtonX + 0x82;
    DAT_ButtonY = DAT_ButtonY + -2;
  }
  switch(DAT_BottomLeftTextDisplayState.currentlyDisplayedTextIsDisplayedUnk) {
  case 1:
    if (DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4 == 8) {
      if (DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 == 0xca) {
        DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 = DAT_00ee1090;
      }
      if (DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 == 0x123) {
        DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 = DAT_00ee1094;
      }
    }
    if (DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4 != 0x4d) {
      Text::TextManager::renderText
                (&DAT_TextManagerObject,
                 DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
                 DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,DAT_ButtonX,
                 DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,FALSE);
      DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_MAP_GAME;
      DAT_TextManagerObject.textSurfaceTarget = RT_SCREEN_MENU;
      return;
    }
    Text::TextManager::renderMultilineText2
              (&DAT_TextManagerObject,TEXT_PANEL_FEEDBACK,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,0x1e0,0x12);
    iVar4 = DAT_ButtonX;
    iVar2 = (DAT_ButtonY - extraout_EAX) + 0x18;
    iVar3 = 0x1e0;
    goto LAB_004f5302;
  case 2:
    iVar3 = Map::Buildings::BuildingsState::convertCommandBuildingTypeToBuildingType
                      (DAT_BottomLeftTextDisplayState.currentlyDisplayedUnktextExtraObject.
                       buildingType);
    param_1 = DAT_BuildingsState.buildingCosts[iVar3].requiredStone_0x4;
    iVar4 = DAT_BuildingsState.buildingCosts[iVar3].requiredWood;
    iVar2 = DAT_BuildingsState.buildingCosts[iVar3].requiredIron_0x8;
    _requiredPitch = DAT_BuildingsState.buildingCosts[iVar3].requiredPitch_0xc;
    _requiredGold = DAT_BuildingsState.buildingCosts[iVar3].requiredGold;
    integer = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
              currentResources[4];
    local_4 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
              currentResources[0xf];
    uVar1 = Map::Buildings::BuildingsState::hasLessWoodThanTheCostOfAWoodcuttersHutAndNoWoodcutters
                      (&DAT_BuildingsState,DAT_GameSynchronyState.currentPlayerSlotID,iVar3);
    if (uVar1 != 0) {
      iVar4 = 0;
    }
    if (DAT_GameCore.gameMode_2 == GM_EDITOR) {
      iVar2 = 0;
      _requiredGold = 0;
      _requiredPitch = 0;
      param_1 = 0;
      iVar4 = 0;
    }
    else if (DAT_GameCore.gameMode_2 == GM_SIEGE_THAT) {
      local_4 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                startResources[0xf];
      integer = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                startResources[4];
      iVar4 = 0;
      _requiredPitch = 0;
      iVar2 = 0;
      Map::Buildings::BuildingsState::getBuildingCost
                (&DAT_BuildingsState,
                 DAT_BottomLeftTextDisplayState.currentlyDisplayedUnktextExtraObject.buildingType,
                 &param_1,&_requiredGold);
    }
    Text::TextManager::renderText
              (&DAT_TextManagerObject,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,DAT_ButtonX,
               DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,FALSE);
    iVar3 = 0x1e;
    if (iVar4 != 0) {
      Text::TextManager::renderNumber2
                (&DAT_TextManagerObject,iVar4,DAT_ButtonX + 0x1e,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,
                 0x12,TRUE,0);
      Rendering::TextureRenderCore::renderGM
                (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x7e,
                 DAT_TextManagerObject.currentXOffset_0x0 + 0x20 + DAT_ButtonX,DAT_ButtonY + -6);
      Text::TextManager::renderInGameTextWithShadow
                (&DAT_TextManagerObject,"(",DAT_ButtonX + 0x40,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,
                 TRUE,0);
      Text::TextManager::renderNumber2
                (&DAT_TextManagerObject,
                 DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                 currentResources[2],DAT_ButtonX + 0x40,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,TRUE,0)
      ;
      Text::TextManager::renderInGameTextWithShadow
                (&DAT_TextManagerObject,")",DAT_ButtonX + 0x40,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,
                 TRUE,0);
      iVar3 = 0x5e;
    }
    if (param_1 != 0) {
      Text::TextManager::renderNumber2
                (&DAT_TextManagerObject,param_1,DAT_ButtonX + iVar3,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,
                 0x12,TRUE,0);
      Rendering::TextureRenderCore::renderGM
                (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x7b,
                 DAT_TextManagerObject.currentXOffset_0x0 + DAT_ButtonX + iVar3 + 2,DAT_ButtonY + -4
                );
      iVar4 = iVar3 + 0x22;
      Text::TextManager::renderInGameTextWithShadow
                (&DAT_TextManagerObject,"(",DAT_ButtonX + iVar4,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12
                 ,TRUE,0);
      Text::TextManager::renderNumber2
                (&DAT_TextManagerObject,integer,DAT_ButtonX + iVar4,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,
                 0x12,TRUE,0);
      Text::TextManager::renderInGameTextWithShadow
                (&DAT_TextManagerObject,")",DAT_ButtonX + iVar4,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12
                 ,TRUE,0);
      iVar3 = iVar3 + 0x40;
    }
    if (iVar2 != 0) {
      Text::TextManager::renderNumber2
                (&DAT_TextManagerObject,iVar2,DAT_ButtonX + iVar3,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,
                 0x12,TRUE,0);
      Rendering::TextureRenderCore::renderGM
                (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x7d,
                 DAT_TextManagerObject.currentXOffset_0x0 + DAT_ButtonX + iVar3 + 2,DAT_ButtonY + -4
                );
      iVar4 = iVar3 + 0x22;
      Text::TextManager::renderInGameTextWithShadow
                (&DAT_TextManagerObject,"(",DAT_ButtonX + iVar4,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12
                 ,TRUE,0);
      Text::TextManager::renderNumber2
                (&DAT_TextManagerObject,
                 DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                 currentResources[6],DAT_ButtonX + iVar4,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,TRUE,0
                );
      Text::TextManager::renderInGameTextWithShadow
                (&DAT_TextManagerObject,")",DAT_ButtonX + iVar4,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12
                 ,TRUE,0);
      iVar3 = iVar3 + 0x40;
    }
    if (_requiredPitch != 0) {
      Text::TextManager::renderNumber2
                (&DAT_TextManagerObject,_requiredPitch,DAT_ButtonX + iVar3,DAT_ButtonY,TTA_LEFT,
                 0xb8eefb,0,0x12,TRUE,0);
      Rendering::TextureRenderCore::renderGM
                (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x9b,
                 DAT_TextManagerObject.currentXOffset_0x0 + DAT_ButtonX + iVar3 + 2,
                 DAT_ButtonY + -10);
      iVar4 = iVar3 + 0x1c;
      Text::TextManager::renderInGameTextWithShadow
                (&DAT_TextManagerObject,"(",DAT_ButtonX + iVar4,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12
                 ,TRUE,0);
      Text::TextManager::renderNumber2
                (&DAT_TextManagerObject,
                 DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                 currentResources[7],DAT_ButtonX + iVar4,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,TRUE,0
                );
      Text::TextManager::renderInGameTextWithShadow
                (&DAT_TextManagerObject,")",DAT_ButtonX + iVar4,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12
                 ,TRUE,0);
      iVar3 = iVar3 + 0x26;
    }
    if (_requiredGold == 0) {
      DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_MAP_GAME;
      DAT_TextManagerObject.textSurfaceTarget = RT_SCREEN_MENU;
      return;
    }
    Text::TextManager::renderNumber2
              (&DAT_TextManagerObject,_requiredGold,DAT_ButtonX + iVar3,DAT_ButtonY,TTA_LEFT,
               0xb8eefb,0,0x12,TRUE,0);
    Rendering::TextureRenderCore::renderGM
              (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x7c,
               DAT_TextManagerObject.currentXOffset_0x0 + DAT_ButtonX + iVar3 + 2,DAT_ButtonY + 6);
    iVar3 = iVar3 + 0x22;
    Text::TextManager::renderInGameTextWithShadow
              (&DAT_TextManagerObject,"(",DAT_ButtonX + iVar3,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,
               TRUE,0);
    Text::TextManager::renderNumber2
              (&DAT_TextManagerObject,local_4,DAT_ButtonX + iVar3,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,
               0x12,TRUE,0);
    iVar3 = DAT_ButtonX + iVar3;
    goto LAB_004f6193;
  case 3:
    iVar4 = (int)DAT_BottomLeftTextDisplayState.countdown / 0xf + DAT_ButtonW;
    if (DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 == 1) {
      Text::TextManager::setTextClipRange
                (&DAT_TextManagerObject,DAT_ButtonX + 0x14,DAT_ButtonW + DAT_ButtonX);
      iVar2 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].crowding;
      if (iVar2 < 0x1f) {
        uVar1 = 2;
      }
      else {
        uVar1 = (uint)(iVar2 < 0x47);
      }
      Text::TextManager::renderText
                (&DAT_TextManagerObject,
                 DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
                 DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 + uVar1,
                 DAT_ButtonX + iVar4,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,FALSE);
      if (DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
          currentPopulation == 0) {
        iVar2 = 0;
      }
      else {
        iVar2 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].crowding;
        if (iVar2 < 0x65) {
          iVar2 = 0;
        }
        else if (iVar2 < 0x79) {
          iVar2 = -0x32;
        }
        else if (iVar2 < 0x8d) {
          iVar2 = -100;
        }
        else if (iVar2 < 0xa1) {
          iVar2 = -0x96;
        }
        else {
          iVar2 = ((0xb4 < iVar2) - 1 & 0x32) - 0xfa;
        }
      }
      iVar3 = DAT_TextManagerObject.currentXOffset_0x0 + DAT_ButtonX + 0x1c + iVar4;
      if (((int)DAT_TextManagerObject.field2_0x8 < iVar3 + 0x14) &&
         (iVar3 < (int)DAT_TextManagerObject.field3_0xc)) {
        Rendering::TransformAndRenderPercentage(iVar3,DAT_ButtonY,iVar2,FALSE);
      }
      Rendering::TextureRenderCore::renderGMWithAlphaMask
                (&DAT_TextureRenderCoreObject,GID_INTERFACE_ICONS_2,0xce,0x7c,0x242,
                 GID_INTERFACE_ICONS_2,0xd0,0);
      Rendering::TextureRenderCore::renderGMWithAlphaMask
                (&DAT_TextureRenderCoreObject,GID_INTERFACE_ICONS_2,0xcf,0x20a,0x242,
                 GID_INTERFACE_ICONS_2,0xd1,0);
      if (iVar4 < -300) {
        DAT_BottomLeftTextDisplayState.countdown = 0;
      }
      Text::TextManager::resetTextClipRange(&DAT_TextManagerObject);
    }
    else if (DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 == 4) {
      iVar4 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
              storedPopularityPercent;
      iVar2 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].popularity;
      iVar3 = 0;
      if (iVar4 <= iVar2) {
        iVar3 = (iVar4 < iVar2) + 1;
      }
      Text::TextManager::renderText
                (&DAT_TextManagerObject,
                 DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,iVar3 + 4,
                 DAT_ButtonX,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,FALSE);
    }
    break;
  case 4:
    Text::TextManager::renderText
              (&DAT_TextManagerObject,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,DAT_ButtonX,
               DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,FALSE);
    Rendering::TextureRenderCore::renderGM
              (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x7b,
               DAT_TextManagerObject.currentXOffset_0x0 + 0x1e + DAT_ButtonX,DAT_ButtonY + -4);
    Text::TextManager::renderInGameTextWithShadow
              (&DAT_TextManagerObject,"(",DAT_ButtonX + 0x3e,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,
               TRUE,0);
    if (DAT_GameCore.gameMode_2 == GM_SIEGE_THAT) {
      iVar4 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
              startResources[4];
    }
    else {
      iVar4 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
              currentResources[4];
    }
    Text::TextManager::renderNumber2
              (&DAT_TextManagerObject,iVar4,DAT_ButtonX + 0x3e,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,
               TRUE,0);
    iVar3 = DAT_ButtonX + 0x3e;
    goto LAB_004f6193;
  case 5:
    Text::TextManager::renderText
              (&DAT_TextManagerObject,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,DAT_ButtonX,
               DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,FALSE);
    break;
  case 6:
    if ((int)DAT_BottomLeftTextDisplayState.currentlyDisplayedUnktextExtraObject < 10) {
      if ((DAT_GameState.mapAndTime.euroRecruitable
           [DAT_BottomLeftTextDisplayState.currentlyDisplayedUnktextExtraObject.buildingType] != 0)
         && ((Text::TextManager::renderText
                        (&DAT_TextManagerObject,
                         DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
                         DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,
                         DAT_ButtonX + 0x104,DAT_ButtonY,TTA_CENTER,0xb8eefb,0,0x12,FALSE),
             DAT_GameSynchronyState.currentGameMode == GM_SOLITARY ||
             (DAT_GameSynchronyState.skirmishTroopsCostGold != 0)))) {
                    /* added by script: "Cost" */
        Text::TextManager::renderText
                  (&DAT_TextManagerObject,TEXT_IN_BARRACKS,2,DAT_ButtonX,DAT_ButtonY,TTA_LEFT,
                   0xb8eefb,0,0x12,FALSE);
        Text::TextManager::renderNumber
                  (&DAT_TextManagerObject,
                   DAT_TroopDefinedData.DAT_BarracksUnitCost
                   [DAT_BottomLeftTextDisplayState.currentlyDisplayedUnktextExtraObject.buildingType
                   ],DAT_ButtonX + 6,DAT_ButtonY,0xb8eefb,0,0x12,TRUE);
        DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_SCREEN_MENU;
        Rendering::TextureRenderCore::renderGM
                  (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x7c,
                   DAT_TextManagerObject.currentXOffset_0x0 + 10 + DAT_ButtonX,DAT_ButtonY);
      }
    }
    else if (DAT_GameState.mapAndTime.euroRecruitable
             [DAT_BottomLeftTextDisplayState.currentlyDisplayedUnktextExtraObject.buildingType -
              M_MAPPER_ROCKY] != 0) {
      Text::TextManager::renderText
                (&DAT_TextManagerObject,
                 DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
                 DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,DAT_ButtonX,
                 DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,FALSE);
    }
    break;
  case 7:
    if (DAT_MenuModalComposition1.activeModalDialogID == MMT_NONE) {
      if (((int)DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 < 0x136) ||
         (0x139 < (int)DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8)) {
        DAT_TextManagerObject.field9_0x24 = 1;
        if ((DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4 == 8) &&
           ((DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 == 0xe5 &&
            ((int)DAT_GameCore.directDrawStatus < 0x700)))) {
          Text::TextManager::renderMultilineText3Unk
                    (&DAT_TextManagerObject,TEXT_BUBBLE_HELP_TEXT,0x158,DAT_ButtonX,DAT_ButtonY,
                     DAT_ButtonW,0xccfaff,0,0x12,0);
        }
        else {
          Text::TextManager::renderMultilineText3Unk
                    (&DAT_TextManagerObject,
                     DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
                     DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,
                     DAT_ButtonX,DAT_ButtonY,DAT_ButtonW,0xccfaff,0,0x11,0);
        }
      }
      else {
        Text::TextManager::renderMultilineText2
                  (&DAT_TextManagerObject,TEXT_BUBBLE_HELP_SUBTEXT,
                   DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 - 0x135,
                   DAT_ButtonW,0x12);
        DAT_TextManagerObject.field9_0x24 = 1;
        Text::TextManager::renderMultilineText3Unk
                  (&DAT_TextManagerObject,TEXT_BUBBLE_HELP_SUBTEXT,
                   DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 - 0x135,
                   DAT_ButtonX,DAT_ButtonY,DAT_ButtonW,0xccfaff,0,0x12,0);
        DAT_TextManagerObject.field9_0x24 = 1;
        Text::TextManager::renderMultilineText3Unk
                  (&DAT_TextManagerObject,TEXT_SKIRMISH_CHOOSE2,
                   DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 - 0x12d,
                   DAT_ButtonX,DAT_ButtonY + extraout_EAX_00,DAT_ButtonW,0xccfaff,0,0x12,0);
      }
    }
    else {
      DAT_BottomLeftTextDisplayState.currentlyDisplayedTextIsDisplayedUnk = 0;
    }
    break;
  case 8:
    Text::TextManager::renderText
              (&DAT_TextManagerObject,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,DAT_ButtonX,
               DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,FALSE);
    iVar3 = 0x1e;
    if (iVar4 != 0) {
      Text::TextManager::renderNumber2
                (&DAT_TextManagerObject,iVar4,DAT_ButtonX + 0x1e,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,
                 0x12,TRUE,0);
      Rendering::TextureRenderCore::renderGM
                (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x7e,
                 DAT_TextManagerObject.currentXOffset_0x0 + 0x20 + DAT_ButtonX,DAT_ButtonY + -6);
      Text::TextManager::renderInGameTextWithShadow
                (&DAT_TextManagerObject,"(",DAT_ButtonX + 0x40,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,
                 TRUE,0);
      Text::TextManager::renderNumber2
                (&DAT_TextManagerObject,
                 DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                 currentResources[2],DAT_ButtonX + 0x40,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,TRUE,0)
      ;
      Text::TextManager::renderInGameTextWithShadow
                (&DAT_TextManagerObject,")",DAT_ButtonX + 0x40,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,
                 TRUE,0);
      iVar3 = 0x5e;
    }
    if (iVar2 == 0) {
      DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_MAP_GAME;
      DAT_TextManagerObject.textSurfaceTarget = RT_SCREEN_MENU;
      return;
    }
    Text::TextManager::renderNumber2
              (&DAT_TextManagerObject,iVar2,DAT_ButtonX + iVar3,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12
               ,TRUE,0);
    Rendering::TextureRenderCore::renderGM
              (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x7b,
               DAT_TextManagerObject.currentXOffset_0x0 + DAT_ButtonX + iVar3 + 2,DAT_ButtonY + -4);
    iVar3 = iVar3 + 0x22;
    Text::TextManager::renderInGameTextWithShadow
              (&DAT_TextManagerObject,"(",DAT_ButtonX + iVar3,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,
               TRUE,0);
    Text::TextManager::renderNumber2
              (&DAT_TextManagerObject,
               DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
               currentResources[4],DAT_ButtonX + iVar3,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,TRUE,0);
    iVar3 = DAT_ButtonX + iVar3;
    goto LAB_004f6193;
  case 9:
    Text::TextManager::renderText
              (&DAT_TextManagerObject,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,DAT_ButtonX,
               DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,FALSE);
    Rendering::TextureRenderCore::renderGM
              (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x7e,
               DAT_TextManagerObject.currentXOffset_0x0 + 0x1e + DAT_ButtonX,DAT_ButtonY + -4);
    Text::TextManager::renderInGameTextWithShadow
              (&DAT_TextManagerObject,"(",DAT_ButtonX + 0x3e,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,
               TRUE,0);
    Text::TextManager::renderNumber2
              (&DAT_TextManagerObject,
               DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
               currentResources[2],DAT_ButtonX + 0x3e,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,TRUE,0);
    iVar3 = DAT_ButtonX + 0x3e;
    goto LAB_004f6193;
  case 10:
    DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 =
         DAT_RenderingDefinedData.field114_0x525a4
         [DAT_UnitsState.selectionSlots
          [DAT_BottomLeftTextDisplayState.currentlyDisplayedUnktextExtraObject.buildingType]];
    if (DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8 != 0) {
      Text::TextManager::renderText
                (&DAT_TextManagerObject,
                 DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
                 DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,DAT_ButtonX,
                 DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,FALSE);
    }
    break;
  case 0xb:
    iVar4 = 0;
    switch(DAT_BottomLeftTextDisplayState.currentlyDisplayedUnktextExtraObject.buildingType) {
    case M_MAPPER_NULL:
    case M_MAPPER_RAISE:
      iVar4 = 0x1e;
      break;
    case M_MAPPER_AREA:
      iVar4 = 4;
      break;
    case M_MAPPER_LOWER:
      iVar4 = 10;
    }
    Text::TextManager::renderText
              (&DAT_TextManagerObject,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,DAT_ButtonX,
               DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,FALSE);
    Text::TextManager::renderNumber2
              (&DAT_TextManagerObject,iVar4,DAT_ButtonX + 0x1e,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,
               TRUE,0);
    Rendering::TextureRenderCore::renderGM
              (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x7c,
               DAT_TextManagerObject.currentXOffset_0x0 + 0x20 + DAT_ButtonX,DAT_ButtonY + -4);
    Text::TextManager::renderInGameTextWithShadow
              (&DAT_TextManagerObject,"(",DAT_ButtonX + 0x40,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,
               TRUE,0);
    Text::TextManager::renderNumber2
              (&DAT_TextManagerObject,
               DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
               currentResources[0xf],DAT_ButtonX + 0x40,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,TRUE,0)
    ;
    iVar3 = DAT_ButtonX + 0x40;
LAB_004f6193:
    Text::TextManager::renderInGameTextWithShadow
              (&DAT_TextManagerObject,")",iVar3,DAT_ButtonY,TTA_LEFT,0xb8eefb,0,0x12,TRUE,0);
    break;
  case 0xc:
    if (((int)DAT_BottomLeftTextDisplayState.currentlyDisplayedUnktextExtraObject.buildingType < 10)
       && ((Text::TextManager::renderText
                      (&DAT_TextManagerObject,
                       DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
                       DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,
                       DAT_ButtonX + 0x104,DAT_ButtonY + 0x98,TTA_CENTER,0xb8eefb,0,0x12,FALSE),
           DAT_GameSynchronyState.currentGameMode == GM_SOLITARY ||
           (DAT_GameSynchronyState.skirmishTroopsCostGold != 0)))) {
                    /* added by script: "Cost" */
      Text::TextManager::renderText
                (&DAT_TextManagerObject,TEXT_IN_BARRACKS,2,DAT_ButtonX + 10,DAT_ButtonY + 0x98,
                 TTA_LEFT,0xb8eefb,0,0x12,FALSE);
      Text::TextManager::renderNumber
                (&DAT_TextManagerObject,
                 DAT_TroopDefinedData.DAT_NonEuroUnitCost
                 [DAT_BottomLeftTextDisplayState.currentlyDisplayedUnktextExtraObject.buildingType],
                 DAT_ButtonX + 0x10,DAT_ButtonY + 0x98,0xb8eefb,0,0x12,TRUE);
      DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_SCREEN_MENU;
      Rendering::TextureRenderCore::renderGM
                (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x7c,
                 DAT_TextManagerObject.currentXOffset_0x0 + 0x14 + DAT_ButtonX,DAT_ButtonY + 0x98);
    }
    break;
  case 0xd:
    iVar4 = DAT_ButtonX;
    iVar2 = DAT_ButtonY;
    iVar3 = DAT_ButtonW;
    if (((DAT_GameCore.currentMenuViewType == MVT_LOBBY_MENU) &&
        (DAT_MenuModalComposition1.activeModalDialogID == MMT_NONE)) &&
       ((DAT_TextManagerObject.gameLanguage != GL_ENGLISH &&
        (DAT_TextManagerObject.gameLanguage != GL_AMERICAN)))) {
      iVar4 = DAT_ButtonX + -0x32;
      iVar3 = DAT_ButtonW + 100;
    }
LAB_004f5302:
    Text::TextManager::renderMultilineText3Unk
              (&DAT_TextManagerObject,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextGroupIndex_0x4,
               DAT_BottomLeftTextDisplayState.currentlyDisplayedUnkTextNumInGroup_0x8,iVar4,iVar2,
               iVar3,0xb8eefb,0,0x12,0);
  }
  DAT_TextManagerObject.textSurfaceTarget = RT_SCREEN_MENU;
  DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_MAP_GAME;
  return;
}

