
// ================= _HoldStrong::Map::Buildings::BuildingsState::isFearFactorBuilding @ 0040a400 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

uint __thiscall
_HoldStrong::Map::Buildings::BuildingsState::isFearFactorBuilding
          (BuildingsState *this,int buildingID)

{
  BuildingTypeShort BVar1;
  
  BVar1 = DAT_BuildingsState.buildings[buildingID].buildingType;
  if (((((((BVar1 != BT_GALLOWS) && (BVar1 != BT_STOCKS)) && (BVar1 != BT_WITCHHOIST)) &&
        ((BVar1 != BT_CESSPIT && (BVar1 != BT_BURNINGSTAKE)))) &&
       ((BVar1 != BT_GIBBET && ((BVar1 != BT_DUNGEON && (BVar1 != BT_STRETCHINGRACK)))))) &&
      (BVar1 != BT_RACKFLOGGING)) &&
     (((((BVar1 != BT_CHOPPINGBLOCK && (BVar1 != BT_DUNKINGSTOOL)) && (BVar1 != BT_MAYPOLE)) &&
       (((BVar1 != BT_GARDEN && (BVar1 != BT_STATUE)) &&
        ((BVar1 != BT_SHRINE && ((BVar1 != BT_DANCINGBEAR && (BVar1 != BT_POND)))))))) &&
      (BVar1 != BT_WELL)))) {
    return (uint)(BVar1 == BT_BEEHIVE);
  }
  return 1;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::pickARandomPositiveFearFactorBuilding @ 0040b090 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Map::Buildings::BuildingsState::pickARandomPositiveFearFactorBuilding
          (BuildingsState *this,int playerID)

{
  BuildingTypeShort BVar1;
  BuildingTypeShort *pBVar2;
  int iVar3;
  BuildingTypeShort *pBVar4;
  int iVar5;
  
  iVar5 = 0;
  if (1 < DAT_BuildingsState.maxBuildingsCount) {
    pBVar4 = &DAT_BuildingsState.buildings[1].buildingType;
    iVar3 = DAT_BuildingsState.maxBuildingsCount + -1;
    pBVar2 = pBVar4;
    do {
      if ((((pBVar2[-1] != 0) && (pBVar2[-1] != BLS_REMOVE)) && ((short)pBVar2[2] == playerID)) &&
         (((((BVar1 = *pBVar2, BVar1 == BT_MAYPOLE || (BVar1 == BT_GARDEN)) ||
            ((BVar1 == BT_STATUE || ((BVar1 == BT_SHRINE || (BVar1 == BT_DANCINGBEAR)))))) ||
           (BVar1 == BT_POND)) || ((BVar1 == BT_WELL || (BVar1 == BT_BEEHIVE)))))) {
        iVar5 = iVar5 + 1;
      }
      pBVar2 = pBVar2 + 0x196;
      iVar3 = iVar3 + -1;
    } while (iVar3 != 0);
    if (0 < iVar5) {
      iVar5 = (int)SEC_RNG.currentNumber2 % iVar5;
      Random::RNG::nextRandomNumber2(&SEC_RNG);
      iVar3 = 1;
      if (1 < DAT_BuildingsState.maxBuildingsCount) {
        do {
          if ((((pBVar4[-1] != 0) && (pBVar4[-1] != BLS_REMOVE)) && ((short)pBVar4[2] == playerID))
             && (((((BVar1 = *pBVar4, BVar1 == BT_MAYPOLE || (BVar1 == BT_GARDEN)) ||
                   ((BVar1 == BT_STATUE || ((BVar1 == BT_SHRINE || (BVar1 == BT_DANCINGBEAR)))))) ||
                  ((BVar1 == BT_POND || ((BVar1 == BT_WELL || (BVar1 == BT_BEEHIVE)))))) &&
                 (iVar5 = iVar5 + -1, iVar5 < 0)))) {
            return iVar3;
          }
          iVar3 = iVar3 + 1;
          pBVar4 = pBVar4 + 0x196;
        } while (iVar3 < DAT_BuildingsState.maxBuildingsCount);
      }
    }
  }
  return 0;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::recomputeAllFearFactors @ 0040b260 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Buildings::BuildingsState::recomputeAllFearFactors(BuildingsState *this)

{
  BuildingTypeShort BVar1;
  int iVar2;
  int *piVar3;
  int iVar4;
  int iVar5;
  BuildingTypeShort *pBVar6;
  int iVar7;
  
  iVar7 = 1;
  DAT_GameState.playerDataArray[1].badStuffCount = 0;
  DAT_GameState.playerDataArray[1].goodStuffCount = 0;
  DAT_GameState.playerDataArray[1].fearFactorLevel = 0;
  DAT_GameState.playerDataArray[2].badStuffCount = 0;
  DAT_GameState.playerDataArray[2].goodStuffCount = 0;
  DAT_GameState.playerDataArray[2].fearFactorLevel = 0;
  DAT_GameState.playerDataArray[3].badStuffCount = 0;
  DAT_GameState.playerDataArray[3].goodStuffCount = 0;
  DAT_GameState.playerDataArray[3].fearFactorLevel = 0;
  DAT_GameState.playerDataArray[4].badStuffCount = 0;
  DAT_GameState.playerDataArray[4].goodStuffCount = 0;
  DAT_GameState.playerDataArray[4].fearFactorLevel = 0;
  DAT_GameState.playerDataArray[5].badStuffCount = 0;
  DAT_GameState.playerDataArray[5].goodStuffCount = 0;
  DAT_GameState.playerDataArray[5].fearFactorLevel = 0;
  DAT_GameState.playerDataArray[6].badStuffCount = 0;
  DAT_GameState.playerDataArray[6].goodStuffCount = 0;
  DAT_GameState.playerDataArray[6].fearFactorLevel = 0;
  DAT_GameState.playerDataArray[7].badStuffCount = 0;
  DAT_GameState.playerDataArray[7].goodStuffCount = 0;
  DAT_GameState.playerDataArray[7].fearFactorLevel = 0;
  DAT_GameState.playerDataArray[8].badStuffCount = 0;
  DAT_GameState.playerDataArray[8].goodStuffCount = 0;
  DAT_GameState.playerDataArray[8].fearFactorLevel = 0;
  if (1 < DAT_BuildingsState.maxBuildingsCount) {
    pBVar6 = &DAT_BuildingsState.buildings[1].buildingType;
    do {
      if ((pBVar6[-1] != 0) && (pBVar6[-1] != BLS_REMOVE)) {
        BVar1 = *pBVar6;
        if (BVar1 == BT_GALLOWS) {
          iVar2 = -1;
        }
        else if (BVar1 == BT_STOCKS) {
          iVar2 = -1;
        }
        else if (BVar1 == BT_WITCHHOIST) {
          iVar2 = -1;
        }
        else if (BVar1 == BT_CESSPIT) {
          iVar2 = -1;
        }
        else if (BVar1 == BT_BURNINGSTAKE) {
          iVar2 = -1;
        }
        else if (BVar1 == BT_GIBBET) {
          iVar2 = -1;
        }
        else if (BVar1 == BT_DUNGEON) {
          iVar2 = -1;
        }
        else if (BVar1 == BT_STRETCHINGRACK) {
          iVar2 = -1;
        }
        else if (BVar1 == BT_RACKFLOGGING) {
          iVar2 = -1;
        }
        else if (BVar1 == BT_CHOPPINGBLOCK) {
          iVar2 = -1;
        }
        else if (BVar1 == BT_DUNKINGSTOOL) {
          iVar2 = -1;
        }
        else {
          if ((((BVar1 != BT_MAYPOLE) && (BVar1 != BT_GARDEN)) && (BVar1 != BT_STATUE)) &&
             ((BVar1 != BT_SHRINE && (BVar1 != BT_DANCINGBEAR)))) goto LAB_0040b3f3;
          iVar2 = 1;
        }
        if (iVar2 < 0) {
          piVar3 = &DAT_GameState.playerDataArray[(short)pBVar6[2]].badStuffCount;
        }
        else {
          if (iVar2 < 1) goto LAB_0040b3f3;
          piVar3 = &DAT_GameState.playerDataArray[(short)pBVar6[2]].goodStuffCount;
        }
        *piVar3 = *piVar3 + 1;
      }
LAB_0040b3f3:
      iVar7 = iVar7 + 1;
      pBVar6 = pBVar6 + 0x196;
    } while (iVar7 < DAT_BuildingsState.maxBuildingsCount);
  }
  iVar7 = 1;
  piVar3 = &DAT_GameState.playerDataArray[1].fearFactorLevel;
  do {
                    /* result = ceiling(currentPopulation/16) */
    iVar5 = ((int)(piVar3[0x13] + (piVar3[0x13] >> 0x1f & 0xfU)) >> 4) + 1;
    iVar2 = piVar3[-1] - piVar3[-2];
    if (iVar2 < 0) {
      iVar4 = -(-iVar2 / iVar5);
      *piVar3 = iVar4;
      piVar3[1] = iVar5 - -iVar2 % iVar5;
      if (iVar4 < -5) {
        *piVar3 = -5;
      }
    }
    else if (iVar2 < 1) {
      piVar3[1] = 0;
    }
    else {
      *piVar3 = iVar2 / iVar5;
      piVar3[1] = iVar5 - iVar2 % iVar5;
      if (5 < iVar2 / iVar5) {
        *piVar3 = 5;
      }
    }
    iVar2 = piVar3[0x31];
    if (((iVar2 != 0) && (piVar3[0x32] == DAT_UnitsState.units[iVar2].uid)) &&
       (DAT_UnitsState.units[iVar2].logicalState == ULS_NORMAL)) {
      iVar2 = *piVar3;
      if (iVar2 < 1) {
        if ((iVar2 < 0) &&
           (iVar2 < (char)DAT_GameSynchronyState.finalResults.finalMaxBadThings[iVar7])) {
          DAT_GameSynchronyState.finalResults.finalMaxBadThings[iVar7] = (byte)iVar2;
        }
      }
      else if ((char)DAT_GameSynchronyState.finalResults.finalMaxGoodThings[iVar7] < iVar2) {
        DAT_GameSynchronyState.finalResults.finalMaxGoodThings[iVar7] = (byte)iVar2;
      }
    }
    piVar3 = piVar3 + 0xe7d;
    iVar7 = iVar7 + 1;
  } while ((int)piVar3 < 0x117e8c0);
  return;
}


// ================= _HoldStrong::UI::Helpers::SomeFearFactorComputation @ 0043e5a0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

undefined4 _HoldStrong::UI::Helpers::SomeFearFactorComputation(void)

{
  uint uVar1;
  undefined4 uVar2;
  
  uVar1 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].fearFactorLevel;
  if ((int)uVar1 < -4) {
    return 0xe;
  }
  if ((int)uVar1 < -2) {
    return 0xf;
  }
  if (0x7fffffff < uVar1) {
    return 0x10;
  }
  if (4 < (int)uVar1) {
    return 0x13;
  }
  uVar2 = 0x12;
  if ((int)uVar1 < 3) {
    uVar2 = 0x11;
  }
  return uVar2;
}


// ================= _HoldStrong::UI::Rendering::RenderStatusMenu_FearFactor @ 0043f2f0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::Rendering::RenderStatusMenu_FearFactor(void)

{
  int iVar1;
  int iVar2;
  char *pcVar3;
  int iVar4;
  int iVar5;
  TextAlignment TVar6;
  BGR24 BVar7;
  int iVar8;
  uint uVar9;
  BOOLEnum BVar10;
  int iVar11;
  int iVar12;
  int iVar13;
  int local_4;
  
  iVar2 = DAT_MenuHandlerState.y;
  iVar1 = DAT_MenuHandlerState.x;
  local_4 = 0;
  if ((DAT_TextManagerObject.gameLanguage != GL_ENGLISH) &&
     (DAT_TextManagerObject.gameLanguage != GL_AMERICAN)) {
    local_4 = -0x14;
  }
  iVar11 = 0;
  BVar10 = FALSE;
  iVar8 = 0x11;
  BVar7 = 0;
  TVar6 = TTA_LEFT;
  iVar5 = DAT_MenuHandlerState.y + 0x1d3;
  iVar4 = DAT_MenuHandlerState.x + 0x19;
  DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_SCREEN_MENU;
                    /* added by script: "Fear Factor" */
  pcVar3 = Text::TextManager::getTextStringInGroupAtOffset
                     (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,2);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,pcVar3,iVar4,iVar5,TVar6,BVar7,iVar8,BVar10,iVar11);
  TextureRenderCore::renderLoadedGfx(&DAT_TextureRenderCoreObject,0,iVar1 + 100,iVar2 + 0x1f1);
  Text::TextManager::renderNumberToScreen2
            (&DAT_TextManagerObject,
             DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
             goodStuffCount,iVar1 + 0x80,iVar2 + 0x235,TTA_LEFT,0,0x11,FALSE,0);
  TextureRenderCore::renderLoadedGfx(&DAT_TextureRenderCoreObject,1,iVar1 + 0xb4,iVar2 + 0x1f1);
  Text::TextManager::renderNumberToScreen2
            (&DAT_TextManagerObject,
             DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].badStuffCount
             ,iVar1 + 0xd0,iVar2 + 0x235,TTA_LEFT,0,0x11,FALSE,0);
  iVar12 = 0;
  BVar10 = FALSE;
  iVar11 = 0x12;
  BVar7 = 0;
  TVar6 = TTA_LEFT;
  iVar5 = local_4 + 0x118 + iVar1;
  iVar4 = iVar5;
  iVar8 = iVar2 + 0x1d8;
                    /* added by script: "Popularity Effect:" */
  pcVar3 = Text::TextManager::getTextStringInGroupAtOffset
                     (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,0x12);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,pcVar3,iVar4,iVar8,TVar6,BVar7,iVar11,BVar10,iVar12);
  uVar9 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].fearFactorLevel;
  if ((int)uVar9 < 1) {
    if (uVar9 < 0x80000000) {
                    /* > -1 ? */
      iVar4 = 0;
    }
    else {
      iVar4 = uVar9 * 0x19;
    }
  }
  else {
    iVar4 = uVar9 * 0x19;
  }
  TransformAndRenderPercentage
            (DAT_TextManagerObject.currentXOffset_0x0 + local_4 + 300 + iVar1,iVar2 + 0x1d8,iVar4,
             FALSE);
  iVar4 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].fearFactorLevel;
  if (iVar4 < 5) {
    if (-5 < iVar4) {
      iVar4 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
              goodStuffCount;
      iVar8 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
              badStuffCount;
      if (iVar8 < iVar4) {
        iVar12 = 0;
        BVar10 = FALSE;
        iVar11 = 0x12;
        BVar7 = 0;
        TVar6 = TTA_LEFT;
        iVar4 = iVar2 + 0x1ec;
        iVar8 = iVar5;
                    /* added by script: "Good things for next level:" */
        pcVar3 = Text::TextManager::getTextStringInGroupAtOffset
                           (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,0x1b);
        Text::TextManager::renderTextToScreen
                  (&DAT_TextManagerObject,pcVar3,iVar8,iVar4,TVar6,BVar7,iVar11,BVar10,iVar12);
        iVar4 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                objectsLeftUntilNextLevel;
      }
      else {
        if (iVar8 <= iVar4) goto LAB_0043f56c;
                    /* added by script: "Bad things for next level:" */
        Text::TextManager::renderText2
                  (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,0x1a,iVar5,iVar2 + 0x1ec,TTA_LEFT,0,
                   0x12,FALSE);
        iVar4 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                objectsLeftUntilNextLevel;
      }
      Text::TextManager::renderNumber2
                (&DAT_TextManagerObject,iVar4,local_4 + 0x11d + iVar1,iVar2 + 0x1ec,TTA_LEFT,
                 0xccfaff,0,0x12,TRUE,0);
      goto LAB_0043f56c;
    }
    iVar4 = 0x18;
  }
  else {
    iVar4 = 0x19;
  }
  iVar11 = iVar2 + 0x1ec;
  iVar13 = 0;
  BVar10 = FALSE;
  iVar12 = 0x12;
  BVar7 = 0;
  TVar6 = TTA_LEFT;
  iVar8 = iVar5;
                    /* added by script: "Maximum cruelty achieved." */
  pcVar3 = Text::TextManager::getTextStringInGroupAtOffset
                     (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,iVar4);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,pcVar3,iVar8,iVar11,TVar6,BVar7,iVar12,BVar10,iVar13);
LAB_0043f56c:
  if (DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].fearFactorLevel == 0
     ) {
    iVar13 = 0;
    iVar12 = 0x12;
    uVar9 = 0;
    iVar11 = 0xfa;
    iVar4 = iVar2 + 0x20a;
    iVar8 = iVar5;
                    /* added by script: "No effect on population." */
    pcVar3 = Text::TextManager::getTextStringInGroupAtOffset
                       (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,10);
    Text::TextManager::renderMultilineText5Unk
              (&DAT_TextManagerObject,pcVar3,iVar8,iVar4,iVar11,uVar9,iVar12,iVar13);
  }
  if (0 < DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].fearFactorLevel)
  {
    iVar13 = 0;
    iVar12 = 0x12;
    uVar9 = 0;
    iVar11 = 0xfa;
    iVar4 = iVar2 + 0x20a;
    iVar8 = iVar5;
                    /* added by script: "People are happier, but idler." */
    pcVar3 = Text::TextManager::getTextStringInGroupAtOffset
                       (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,0xb);
    Text::TextManager::renderMultilineText5Unk
              (&DAT_TextManagerObject,pcVar3,iVar8,iVar4,iVar11,uVar9,iVar12,iVar13);
  }
  if (DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].fearFactorLevel < 0)
  {
    iVar13 = 0;
    iVar12 = 0x12;
    uVar9 = 0;
    iVar11 = 0xfa;
    iVar4 = iVar2 + 0x20a;
    iVar8 = iVar5;
                    /* added by script: "People are less happy, but more efficient." */
    pcVar3 = Text::TextManager::getTextStringInGroupAtOffset
                       (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,0xc);
    Text::TextManager::renderMultilineText5Unk
              (&DAT_TextManagerObject,pcVar3,iVar8,iVar4,iVar11,uVar9,iVar12,iVar13);
  }
  iVar11 = 0;
  BVar10 = FALSE;
  iVar8 = 0x12;
  BVar7 = 0;
  TVar6 = TTA_LEFT;
  iVar4 = iVar2 + 0x23c;
                    /* added by script: "Efficiency %:" */
  pcVar3 = Text::TextManager::getTextStringInGroupAtOffset
                     (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,0x13);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,pcVar3,iVar5,iVar4,TVar6,BVar7,iVar8,BVar10,iVar11);
  Text::TextManager::renderNumber2
            (&DAT_TextManagerObject,
             DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
             fearFactorProductivityUnk,local_4 + 0x11d + iVar1,iVar2 + 0x23d,TTA_LEFT,0xccfaff,0,
             0x12,TRUE,0);
  DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_MAP_GAME;
  return;
}


// ================= _HoldStrong::Game::GameStateStructures::updateFearFactorProductivity @ 00458ec0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Game::GameStateStructures::updateFearFactorProductivity(GameStateStructures *this)

{
  uint uVar1;
  int *piVar2;
  
  piVar2 = &DAT_GameState.playerDataArray[1].fearFactorProductivityUnk;
  do {
    uVar1 = piVar2[6];
    if ((int)uVar1 < -4) {
      *piVar2 = 0x96;
    }
    else if ((int)uVar1 < -3) {
      *piVar2 = 0x8c;
    }
    else if ((int)uVar1 < -2) {
      *piVar2 = 0x82;
    }
    else if ((int)uVar1 < -1) {
      *piVar2 = 0x78;
    }
    else if (uVar1 < 0x80000000) {
      if (uVar1 == 0) {
        *piVar2 = 100;
      }
      else if ((int)uVar1 < 2) {
        *piVar2 = 0x5a;
      }
      else if ((int)uVar1 < 3) {
        *piVar2 = 0x50;
      }
      else if ((int)uVar1 < 4) {
        *piVar2 = 0x46;
      }
      else {
        *piVar2 = ((4 < (int)uVar1) - 1 & 10) + 0x32;
      }
    }
    else {
      *piVar2 = 0x6e;
    }
    piVar2 = piVar2 + 0xe7d;
  } while ((int)piVar2 < 0x117e8a8);
  return;
}


// ================= _HoldStrong::Map::TileMapState::rotateFearFactorBuildingVariations @ 004f8300 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::rotateFearFactorBuildingVariations(TileMapState *this)

{
  DWORD DVar1;
  
  DVar1 = timeGetTime();
  if (DAT_TileMapState.field80_0x554894 == 5) {
    if (DAT_TileMapState.rockOrientation == 0) {
      DAT_TileMapState.rockOrientation = 2;
    }
    else if (DAT_TileMapState.rockOrientation == 2) {
      DAT_TileMapState.rockOrientation = 4;
    }
    else {
      DAT_TileMapState.rockOrientation = (DAT_TileMapState.rockOrientation != 4) - 1 & 6;
    }
  }
  if ((int)(DAT_TileMapState.lastTime + 1000) <= (int)DVar1) {
    DAT_TileMapState.lastTime = DVar1;
    DAT_TileMapState.field78_0x55488c = (DAT_TileMapState.field78_0x55488c == 0x50) + 0x50;
    if (DAT_TileMapState.field80_0x554894 == 0) {
      if (DAT_TileMapState.rockOrientation == 0) {
        DAT_TileMapState.rockOrientation = 2;
      }
      else if (DAT_TileMapState.rockOrientation == 2) {
        DAT_TileMapState.rockOrientation = 4;
      }
      else {
        DAT_TileMapState.rockOrientation = (DAT_TileMapState.rockOrientation != 4) - 1 & 6;
      }
    }
    switch(DAT_TileMapState.currentMapperCommand) {
    case M_MAPPER_GARDEN1:
    case M_MAPPER_GARDEN2:
    case M_MAPPER_GARDEN3:
    case M_MAPPER_GARDEN4:
    case M_MAPPER_GARDEN5:
    case M_MAPPER_GARDEN7:
    case M_MAPPER_GARDEN8:
    case M_MAPPER_GARDEN10:
    case M_MAPPER_GARDEN11:
    case M_MAPPER_CESS_PIT1:
    case M_MAPPER_CESS_PIT2:
    case M_MAPPER_CESS_PIT3:
    case M_MAPPER_STATUE1:
    case M_MAPPER_STATUE2:
    case M_MAPPER_STATUE3:
    case M_MAPPER_STATUE4:
    case M_MAPPER_SHRINE1:
    case M_MAPPER_POND1:
    case M_MAPPER_POND3_LARGE1:
      DAT_TileMapState.currentMapperCommand = DAT_TileMapState.currentMapperCommand + M_MAPPER_AREA;
      return;
    case M_MAPPER_GARDEN6:
      DAT_TileMapState.currentMapperCommand = M_MAPPER_GARDEN1;
      return;
    case M_MAPPER_GARDEN9:
      DAT_TileMapState.currentMapperCommand = M_MAPPER_GARDEN7;
      return;
    case M_MAPPER_GARDEN12:
      DAT_TileMapState.currentMapperCommand = M_MAPPER_GARDEN10;
      return;
    case M_MAPPER_CESS_PIT4:
      DAT_TileMapState.currentMapperCommand = M_MAPPER_CESS_PIT1;
      break;
    case M_MAPPER_STATUE5:
      DAT_TileMapState.currentMapperCommand = M_MAPPER_STATUE1;
      return;
    case M_MAPPER_SHRINE2:
      DAT_TileMapState.currentMapperCommand = M_MAPPER_SHRINE1;
      return;
    case M_MAPPER_POND2_SMALL:
      DAT_TileMapState.currentMapperCommand = M_MAPPER_POND1;
      return;
    case M_MAPPER_POND4_LARGE2:
      DAT_TileMapState.currentMapperCommand = M_MAPPER_POND3_LARGE1;
      return;
    }
  }
  return;
}


// ================= _HoldStrong::Map::TileMapState::placePositiveFearfactor @ 00506f40 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::placePositiveFearfactor
          (TileMapState *this,int playerID,uint x,uint y,undefined4 buildingType,
          undefined4 variation,uint buildingSize,undefined4 param_7,undefined4 height)

{
  int buildingID;
  int iVar1;
  TileMapState *this_00;
  int iVar2;
  
  iVar2 = 0;
  buildingID = Buildings::BuildingsState::setupBuildingData
                         (&DAT_BuildingsState,playerID,x,y,height,(int)(short)buildingType,
                          buildingSize,playerID,(int)(short)variation);
  DAT_TileMapState.placedBuildingID = buildingID;
  do {
    getBuildingSizeIndexMappingData(iVar2,buildingSize);
    iVar1 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.buildingY + y].addXgetTile +
            DAT_TileMapState.buildingX + x;
    if (iVar2 < 0x24) {
      *(int *)(DAT_BuildingsState.buildings[buildingID].workers + iVar2 * 2 + 8) = iVar1;
    }
    DAT_TileMapState.HeightLayer[iVar1] = (byte)height;
    DAT_TileMapState.LogicLayer[iVar1] = DAT_TileMapState.LogicLayer[iVar1] | 0x400;
    DAT_TileMapState.BuildingLayer[iVar1] = (ushort)buildingID;
    iVar2 = iVar2 + 1;
    DAT_TileMapState.ChangedLayer[iVar1] = 2;
  } while (iVar2 < DAT_TileMapState.constructionTileCount);
  setMiscDisplayLayer(buildingID);
  updatePathLinkagesForBuilding(this_00,buildingID);
  if (((playerID == DAT_GameSynchronyState.currentPlayerSlotID) &&
      (DAT_GameState.playerDataArray[playerID].availablePeasantsAtFire <
       (int)DAT_BuildingsState.buildings[buildingID].buildingTypeBasedEmployeeCount)) &&
     ((DAT_GameState.playerDataArray[playerID].populationCap <=
       DAT_GameState.playerDataArray[playerID].currentPopulation ||
      (DAT_GameState.playerDataArray[playerID].popularity < 5000)))) {
    UI::BottomLeftTextDisplayState::setBottomLeftTextDisplayText
              (&DAT_BottomLeftTextDisplayState,1,0x4d,1,(TextMessageBLLookupStructUnion)0x0,100,6000
              );
  }
  return;
}


// ================= _HoldStrong::Map::Units::UnitsState::ComputeDamageFearFactorBonus @ 005311f0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Map::Units::UnitsState::ComputeDamageFearFactorBonus
          (UnitsState *this,int damage,int playerID)

{
  return ((DAT_GameState.playerDataArray[playerID].fearFactorLevel + 0x14) * damage * 5) / 100;
}

