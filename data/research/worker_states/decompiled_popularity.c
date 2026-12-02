
// ================= _HoldStrong::UI::RenderGoldValue @ 00433780 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::RenderGoldValue(void)

{
  int numberToRenderUnk;
  int iVar1;
  int iVar2;
  int iVar3;
  int iVar4;
  int iVar5;
  int iVar6;
  int local_c;
  
  iVar2 = DAT_GameSynchronyState.currentPlayerSlotID;
  iVar3 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].populationCap;
  iVar5 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
          currentPopulation;
  numberToRenderUnk =
       DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].popularity / 100;
  iVar4 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].currentResources
          [0xf];
  DAT_TextManagerObject.currentXOffset_0x0 =
       (int)DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x2e] + 0x7b].width;
  iVar6 = 0;
  if (999 < iVar4) {
    iVar6 = 2;
  }
  if (iVar4 < 1) {
    iVar4 = 0;
    local_c = 0xff;
  }
  else {
    local_c = 0x7d3e;
  }
  iVar6 = iVar6 + 1;
  iVar1 = Text::TextManager::calcRenderedNumberWidth(&DAT_TextManagerObject,iVar4,iVar6);
  if (99999 < iVar4) {
    iVar1 = iVar1 + -2;
  }
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,iVar4,(DAT_MenuHandlerState.x - iVar1) + 0x2e7,
             DAT_MenuHandlerState.y + 0x219,5,local_c,iVar6,0);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,iVar4,(DAT_MenuHandlerState.x - iVar1) + 0x2e7,
             DAT_MenuHandlerState.y + 0x219,4,local_c,iVar6,1);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,iVar4,(DAT_MenuHandlerState.x - iVar1) + 0x2e7,
             DAT_MenuHandlerState.y + 0x219,3,local_c,iVar6,1);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,iVar4,(DAT_MenuHandlerState.x - iVar1) + 0x2e7,
             DAT_MenuHandlerState.y + 0x219,2,local_c,iVar6,1);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,iVar4,(DAT_MenuHandlerState.x - iVar1) + 0x2e7,
             DAT_MenuHandlerState.y + 0x219,1,local_c,iVar6,1);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,iVar4,(DAT_MenuHandlerState.x - iVar1) + 0x2e7,
             DAT_MenuHandlerState.y + 0x219,0,local_c,iVar6,1);
  local_c = 0;
  iVar4 = ((100 < DAT_GameState.playerDataArray[iVar2].crowding) - 1 & 0x7c3f) + 0xff;
  if (iVar3 == 0) {
    iVar4 = 0x7d3e;
  }
  else {
    if (99 < iVar3) {
      local_c = 2;
    }
    if (-1 < iVar5) {
      if (99 < iVar5) {
        local_c = 2;
      }
      goto LAB_004339a1;
    }
  }
  iVar5 = 0;
LAB_004339a1:
  iVar6 = local_c + 1;
  iVar2 = Text::TextManager::calcRenderedNumberWidth(&DAT_TextManagerObject,iVar5,iVar6);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,iVar5,(DAT_MenuHandlerState.x - iVar2) + 0x2d9,
             DAT_MenuHandlerState.y + 0x228,2,iVar4,iVar6,0);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,iVar5,(DAT_MenuHandlerState.x - iVar2) + 0x2d9,
             DAT_MenuHandlerState.y + 0x228,1,iVar4,iVar6,1);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,iVar5,(DAT_MenuHandlerState.x - iVar2) + 0x2d9,
             DAT_MenuHandlerState.y + 0x228,0,iVar4,iVar6,1);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,iVar5,DAT_MenuHandlerState.x + 0x2d9,
             DAT_MenuHandlerState.y + 0x228,-1,iVar4,iVar6,0);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,iVar3,DAT_MenuHandlerState.x + 0x2d7 + local_c,
             DAT_MenuHandlerState.y + 0x228,2,iVar4,iVar6,1);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,iVar3,DAT_MenuHandlerState.x + 0x2d7 + local_c,
             DAT_MenuHandlerState.y + 0x228,1,iVar4,iVar6,1);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,iVar3,DAT_MenuHandlerState.x + 0x2d7 + local_c,
             DAT_MenuHandlerState.y + 0x228,0,iVar4,iVar6,1);
  iVar3 = ((0x31 < numberToRenderUnk) - 1 & 0xffff83c1) + 0x7d3e;
  iVar5 = Text::TextManager::calcRenderedNumberWidth(&DAT_TextManagerObject,numberToRenderUnk,0);
  iVar5 = iVar5 / 2;
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,numberToRenderUnk,(DAT_MenuHandlerState.x - iVar5) + 0x2eb,
             DAT_MenuHandlerState.y + 0x203,2,iVar3,0,0);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,numberToRenderUnk,(DAT_MenuHandlerState.x - iVar5) + 0x2eb,
             DAT_MenuHandlerState.y + 0x203,1,iVar3,0,1);
  Text::TextManager::renderPartOfNumberUnk
            (&DAT_TextManagerObject,numberToRenderUnk,(DAT_MenuHandlerState.x - iVar5) + 0x2eb,
             DAT_MenuHandlerState.y + 0x203,0,iVar3,0,1);
  return;
}


// ================= _HoldStrong::UI::Rendering::TransformAndRenderPercentage @ 00433c20 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __cdecl
_HoldStrong::UI::Rendering::TransformAndRenderPercentage
          (int xPos,int yPos,int valueUnk,BOOLEnum otherImageFlagUnk)

{
  int integer;
  RenderTargetInt RVar1;
  uint color;
  int imageID;
  int iVar2;
  
  RVar1 = DAT_TextureRenderCoreObject.drawBufferChoiceValue;
  integer = (valueUnk * 4) / 100;
  DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_SCREEN_MENU;
  if (integer < 1) {
    imageID = (integer != 0) + 0x81;
  }
  else {
    imageID = 0x80;
  }
  if (otherImageFlagUnk == FALSE) {
    imageID = imageID + 3;
    iVar2 = 1;
  }
  else {
    iVar2 = -4;
  }
  if (integer < 1) {
    color = (-(uint)(integer != 0) & 0xff471204) + 0xb8eefb;
  }
  else {
    color = 0xff00;
  }
  DAT_TextManagerObject.field8_0x20 = 1;
  Text::TextManager::renderNumber2
            (&DAT_TextManagerObject,integer,xPos + -2,yPos + 1,TTA_RIGHT,color,0,0x12,FALSE,0);
  TextureRenderCore::renderGM
            (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,imageID,xPos,iVar2 + yPos);
  DAT_TextManagerObject.field8_0x20 = 0;
  DAT_TextureRenderCoreObject.drawBufferChoiceValue = RVar1;
  return;
}


// ================= _HoldStrong::UI::Rendering::RenderStatusMenu_Religion @ 0043fe10 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::Rendering::RenderStatusMenu_Religion(void)

{
  int iVar1;
  int iVar2;
  int iVar3;
  char *pcVar4;
  int iVar5;
  TextAlignment TVar6;
  BGR24 BVar7;
  int iVar8;
  BOOLEnum BVar9;
  int iVar10;
  int iVar11;
  int blendStrength;
  int local_4;
  
  iVar2 = DAT_MenuHandlerState.y;
  iVar1 = DAT_MenuHandlerState.x;
  DAT_00b98448 = DAT_00b98448 + 1;
  if (0x28 < DAT_00b98448) {
    DAT_00b98448 = 0;
  }
  TextureRenderCore::renderLoadedGfx
            (&DAT_TextureRenderCoreObject,1,DAT_MenuHandlerState.x + 0xe,
             DAT_MenuHandlerState.y + 0x1e9);
  iVar10 = 0;
  BVar9 = FALSE;
  iVar8 = 0x11;
  BVar7 = 0;
  TVar6 = TTA_LEFT;
  iVar3 = DAT_MenuHandlerState.y + 0x1d3;
  iVar5 = DAT_MenuHandlerState.x + 0x19;
  DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_SCREEN_MENU;
                    /* added by script: "Religion" */
  pcVar4 = Text::TextManager::getTextStringInGroupAtOffset
                     (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,8);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,pcVar4,iVar5,iVar3,TVar6,BVar7,iVar8,BVar9,iVar10);
  TextureRenderCore::renderLoadedGfx(&DAT_TextureRenderCoreObject,0,iVar1 + 0x78,iVar2 + 0x1e2);
  iVar11 = 0;
  BVar9 = FALSE;
  iVar10 = 0x12;
  BVar7 = 0;
  TVar6 = TTA_LEFT;
  iVar3 = iVar1 + 0xdc;
  iVar5 = iVar3;
  iVar8 = iVar2 + 0x1d6;
                    /* added by script: "Total priests" */
  pcVar4 = Text::TextManager::getTextStringInGroupAtOffset
                     (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,0x16);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,pcVar4,iVar5,iVar8,TVar6,BVar7,iVar10,BVar9,iVar11);
  Text::TextManager::renderNumberToScreen2
            (&DAT_TextManagerObject,
             DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
             priestCountUnk,iVar1 + 0xe2,iVar2 + 0x1d6,TTA_LEFT,0,0x12,TRUE,0);
  iVar11 = 0;
  BVar9 = FALSE;
  iVar10 = 0x12;
  BVar7 = 0;
  TVar6 = TTA_LEFT;
  iVar5 = iVar3;
  iVar8 = iVar2 + 0x1ec;
                    /* added by script: "Blessed People %" */
  pcVar4 = Text::TextManager::getTextStringInGroupAtOffset
                     (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,0x11);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,pcVar4,iVar5,iVar8,TVar6,BVar7,iVar10,BVar9,iVar11);
  Text::TextManager::renderNumberToScreen2
            (&DAT_TextManagerObject,
             DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
             blessedPeoplePercentage,iVar1 + 0xe1,iVar2 + 0x1ec,TTA_LEFT,0,0x12,TRUE,0);
  iVar11 = 0;
  BVar9 = FALSE;
  iVar10 = 0x12;
  BVar7 = 0;
  TVar6 = TTA_LEFT;
  iVar5 = iVar3;
  iVar8 = iVar2 + 0x202;
                    /* added by script: "Popularity Effect:" */
  pcVar4 = Text::TextManager::getTextStringInGroupAtOffset
                     (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,0x12);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,pcVar4,iVar5,iVar8,TVar6,BVar7,iVar10,BVar9,iVar11);
  iVar5 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
          blessedPeoplePercentage;
  if (iVar5 < 0x19) {
    iVar5 = 0;
  }
  else if (iVar5 < 0x32) {
    iVar5 = 0x32;
  }
  else if (iVar5 < 0x4b) {
    iVar5 = 100;
  }
  else {
    iVar5 = ((0x5e < iVar5) - 1 & 0xffffffce) + 200;
  }
  TransformAndRenderPercentage
            (DAT_TextManagerObject.currentXOffset_0x0 + 0xf0 + iVar1,iVar2 + 0x202,iVar5,TRUE);
  iVar5 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
          blessedPeoplePercentage;
  if (iVar5 < 0x19) {
    local_4 = 0x19;
LAB_00440039:
    blendStrength = 0;
    BVar9 = FALSE;
    iVar11 = 0x12;
    BVar7 = 0;
    TVar6 = TTA_LEFT;
    iVar5 = iVar2 + 0x218;
    iVar8 = iVar3;
    iVar10 = iVar5;
                    /* added by script: "Next level at" */
    pcVar4 = Text::TextManager::getTextStringInGroupAtOffset
                       (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,0x1c);
    Text::TextManager::renderTextToScreen
              (&DAT_TextManagerObject,pcVar4,iVar8,iVar10,TVar6,BVar7,iVar11,BVar9,blendStrength);
    Text::TextManager::renderNumberToScreen2
              (&DAT_TextManagerObject,local_4,iVar1 + 0xe1,iVar5,TTA_LEFT,0,0x12,TRUE,0);
    iVar11 = 0;
    BVar9 = TRUE;
    iVar10 = 0x12;
    BVar7 = 0;
    TVar6 = TTA_LEFT;
    iVar8 = iVar1 + 0xe2;
    pcVar4 = "%";
  }
  else {
    if (iVar5 < 0x32) {
      local_4 = 0x32;
      goto LAB_00440039;
    }
    if (iVar5 < 0x4b) {
      local_4 = 0x4b;
      goto LAB_00440039;
    }
    if (iVar5 < 0x5f) {
      local_4 = 100;
      goto LAB_00440039;
    }
    iVar11 = 0;
    BVar9 = FALSE;
    iVar10 = 0x12;
    BVar7 = 0;
    TVar6 = TTA_LEFT;
    iVar5 = iVar2 + 0x218;
    iVar8 = iVar3;
                    /* added by script: "Max bonus achieved." */
    pcVar4 = Text::TextManager::getTextStringInGroupAtOffset
                       (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,0x1d);
  }
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,pcVar4,iVar8,iVar5,TVar6,BVar7,iVar10,BVar9,iVar11);
  iVar5 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].ownsCathedralUnk
  ;
  if (iVar5 == 0) {
LAB_00440111:
    if (DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].ownsChurchUnk == 0
       ) goto LAB_00440145;
    iVar5 = 0x15;
  }
  else if (DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].ownsChurchUnk
           == 0) {
    if (iVar5 == 0) goto LAB_00440111;
    iVar5 = 0x14;
  }
  else {
    iVar5 = 0x20;
  }
  iVar8 = iVar2 + 0x23c;
  iVar11 = 0;
  BVar9 = FALSE;
  iVar10 = 0x12;
  BVar7 = 0;
  TVar6 = TTA_LEFT;
                    /* added by script: "Church bonus" */
  pcVar4 = Text::TextManager::getTextStringInGroupAtOffset
                     (&DAT_TextManagerObject,TEXT_REPORT_BUTTONS,iVar5);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,pcVar4,iVar3,iVar8,TVar6,BVar7,iVar10,BVar9,iVar11);
LAB_00440145:
  iVar3 = 0;
  if (DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].ownsChurchUnk != 0)
  {
    iVar3 = 0x19;
  }
  if (DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].ownsCathedralUnk !=
      0) {
    iVar3 = iVar3 + 0x32;
  }
  if (iVar3 != 0) {
    TransformAndRenderPercentage
              (DAT_TextManagerObject.currentXOffset_0x0 + 0xfa + iVar1,iVar2 + 0x23c,iVar3,TRUE);
  }
  DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_MAP_GAME;
  return;
}


// ================= _HoldStrong::Game::GameStateStructures::updatePopularity @ 0045b830 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall _HoldStrong::Game::GameStateStructures::updatePopularity(GameStateStructures *this)

{
  int *piVar1;
  int *piVar2;
  short sVar3;
  int iVar4;
  int iVar5;
  int iVar6;
  BOOLEnum BVar7;
  uint uVar8;
  SpeechEffectID speechID;
  uint local_10;
  uint local_c;
  int _playerID;
  uint _popChangeFearFactor;
  
  _popChangeFearFactor = 0;
  if (DAT_GameState.mapAndTime.weekChanged != 0) {
    recomputeReligionBonuses(&DAT_GameState);
    _playerID = 1;
    do {
      if ((0 < DAT_GameState.playerDataArray[_playerID].keep.id) &&
         (0 < DAT_GameState.playerDataArray[_playerID].campground.id)) {
        if ((DAT_GameCore.gameMode_2 == GM_BUILDERUnk) &&
           (DAT_MapPropertiesState.SEC_U3_MapType2_1 == MT_SIEGE)) {
          DAT_GameState.playerDataArray[_playerID].popularity =
               -(uint)(DAT_GameSynchronyState.currentPlayerSlotID != 2) & 10000;
        }
        else {
          iVar4 = DAT_GameState.playerDataArray[_playerID].currentPopulation;
          if ((iVar4 < 4) && (DAT_GameState.playerDataArray[_playerID].popularity < 5000)) {
                    /* 75(00) */
            DAT_GameState.playerDataArray[_playerID].popularity = 0x1d4c;
          }
          else {
            iVar5 = DAT_GameState.playerDataArray[_playerID].currentResources[0xf];
            piVar1 = &DAT_GameState.playerDataArray[_playerID].popularity;
            DAT_GameState.playerDataArray[_playerID].storedPopularityPercent =
                 DAT_GameState.playerDataArray[_playerID].popularity;
            iVar6 = DAT_GameState.playerDataArray[_playerID].foodTypesInStock;
            local_10 = 0;
            if (iVar6 < 1) {
              piVar2 = &DAT_GameState.playerDataArray[_playerID].weeksWithoutFood;
              *piVar2 = *piVar2 + 1;
            }
            else {
              DAT_GameState.playerDataArray[_playerID].weeksWithoutFood = 0;
            }
            if (iVar4 < 1) {
              uVar8 = 200;
            }
            else if (iVar6 < 1) {
                    /* -200 */
              uVar8 = 0xffffff38;
            }
            else {
              iVar4 = DAT_GameState.playerDataArray[_playerID].rationsSetting;
              if (iVar4 == 0) {
                    /* -200 */
                uVar8 = 0xffffff38;
              }
              else if (iVar4 == 1) {
                    /* -101? */
                uVar8 = 0xffffff9c;
              }
              else if (iVar4 == 2) {
                uVar8 = 0;
              }
              else if (iVar4 == 4) {
                uVar8 = 200;
              }
              else {
                uVar8 = 100;
                if (iVar4 != 3) {
                    /* different way of saying 0 */
                  uVar8 = _popChangeFearFactor;
                }
              }
            }
            iVar4 = DAT_GameState.playerDataArray[_playerID].foodTypesCurrentlyEaten;
            if (iVar4 == 2) {
              uVar8 = uVar8 + 0x19;
            }
            else if (iVar4 == 3) {
              uVar8 = uVar8 + 0x32;
            }
            else if (iVar4 == 4) {
              uVar8 = uVar8 + 0x4b;
            }
                    /* sets popularity */
            *piVar1 = *piVar1 + uVar8;
            DAT_GameState.playerDataArray[_playerID].popularityChangeBasedOnFood = uVar8;
            if ((int)uVar8 < 0) {
              local_10 = uVar8;
            }
            local_c = (uint)((int)uVar8 < 0);
            iVar4 = DAT_GameState.playerDataArray[_playerID].crowding;
            if (iVar4 < 0x65) {
              uVar8 = 0;
            }
            else if (iVar4 < 0x79) {
                    /* -50 */
              uVar8 = 0xffffffce;
            }
            else if (iVar4 < 0x8d) {
                    /* -100 */
              uVar8 = 0xffffff9c;
            }
            else if (iVar4 < 0xa1) {
                    /* -150 */
              uVar8 = 0xffffff6a;
            }
            else {
                    /* -200 or -250 */
              uVar8 = ((0xb4 < iVar4) - 1 & 0x32) - 0xfa;
            }
            *piVar1 = *piVar1 + uVar8;
            DAT_GameState.playerDataArray[_playerID].popularityChangeBasedOnCrowding = uVar8;
            if ((int)uVar8 < (int)local_10) {
              local_c = 2;
              local_10 = uVar8;
            }
            iVar4 = DAT_GameState.playerDataArray[_playerID].taxesSetting;
            if ((iVar4 < 3) && (iVar5 < 1)) {
              uVar8 = 0x19;
            }
            else if (iVar4 == 0) {
              uVar8 = 0xaf;
            }
            else if (iVar4 == 1) {
              uVar8 = 0x7d;
            }
            else if (iVar4 == 2) {
              uVar8 = 0x4b;
            }
            else if (iVar4 == 3) {
              uVar8 = 0x19;
            }
            else if (iVar4 == 4) {
                    /* -50 */
              uVar8 = 0xffffffce;
            }
            else if (iVar4 == 5) {
                    /* -100 */
              uVar8 = 0xffffff9c;
            }
            else if (iVar4 == 6) {
                    /* -150 */
              uVar8 = 0xffffff6a;
            }
            else if (iVar4 == 7) {
                    /* -200 */
              uVar8 = 0xffffff38;
            }
            else if (iVar4 == 8) {
                    /* -300 */
              uVar8 = 0xfffffed4;
            }
            else if (iVar4 == 9) {
                    /* -400 */
              uVar8 = 0xfffffe70;
            }
            else {
                    /* True is always 1, False is 0
                       -100
                       so if _taxes == 11: -600! */
              uVar8 = (-(uint)(iVar4 != 10) & 0xffffff9c) - 500;
            }
            *piVar1 = *piVar1 + uVar8;
            iVar4 = *piVar1;
            DAT_GameState.playerDataArray[_playerID].popularityChangeBasedOnTax = uVar8;
            if ((int)uVar8 < (int)local_10) {
              local_c = 4;
              local_10 = uVar8;
            }
            DAT_GameState.playerDataArray[_playerID].field642_0x2168 = 0;
            if (0 < (int)local_10) {
              local_10 = 0;
              local_c = 3;
            }
            uVar8 = -(uint)(DAT_GameState.playerDataArray[_playerID].areCarnivalUnitsPresent !=
                           FALSE) & 400;
            *piVar1 = iVar4 + uVar8;
            DAT_GameState.playerDataArray[_playerID].popularityChangeBasedOnFair = uVar8;
            if ((int)uVar8 < (int)local_10) {
              local_c = 5;
              local_10 = uVar8;
            }
            iVar4 = DAT_GameState.playerDataArray[_playerID].blessedPeoplePercentage;
            if (iVar4 < 0x19) {
              uVar8 = 0;
            }
            else if (iVar4 < 0x32) {
              uVar8 = 0x32;
            }
            else if (iVar4 < 0x4b) {
              uVar8 = 100;
            }
            else {
                    /* -50 */
                    /* < 95? => 150
                       >= 95? 200 */
              uVar8 = ((0x5e < iVar4) - 1 & 0xffffffce) + 200;
            }
            if (DAT_GameState.playerDataArray[_playerID].ownsChurchUnk != 0) {
              uVar8 = uVar8 + 0x19;
            }
            if (DAT_GameState.playerDataArray[_playerID].ownsCathedralUnk != 0) {
              uVar8 = uVar8 + 0x32;
            }
            if ((int)uVar8 < 0) {
              uVar8 = 0;
            }
            *piVar1 = *piVar1 + uVar8;
            piVar2 = &DAT_GameState.playerDataArray[_playerID].popularityReligionBasedDiv25;
            *piVar2 = *piVar2 + (int)uVar8 / 0x19;
            DAT_GameState.playerDataArray[_playerID].popularityChangeBasedOnReligion = uVar8;
            if ((int)uVar8 < (int)local_10) {
              local_c = 6;
              local_10 = uVar8;
            }
            uVar8 = computeAleCoverage(&DAT_GameState,_playerID);
            DAT_GameState.playerDataArray[_playerID].beerPercentage = uVar8;
            if ((int)uVar8 < 0x19) {
              uVar8 = 0;
            }
            else if ((int)uVar8 < 0x32) {
              uVar8 = 0x32;
            }
            else if ((int)uVar8 < 0x4b) {
              uVar8 = 100;
            }
            else {
                    /* if aleCoverage > 99: 200; else: 150 */
              uVar8 = ((99 < (int)uVar8) - 1 & 0xffffffce) + 200;
            }
            *piVar1 = *piVar1 + uVar8;
            DAT_GameState.playerDataArray[_playerID].popularityChangeAleBased = uVar8;
            if ((int)uVar8 < (int)local_10) {
              local_c = 7;
              local_10 = uVar8;
            }
            _popChangeFearFactor = DAT_GameState.playerDataArray[_playerID].fearFactorLevel;
            if ((int)_popChangeFearFactor < 1) {
              if (_popChangeFearFactor < 0x80000000) {
                _popChangeFearFactor = 0;
              }
              else {
                    /* 25 */
                _popChangeFearFactor = _popChangeFearFactor * 0x19;
              }
            }
            else {
              _popChangeFearFactor = _popChangeFearFactor * 0x19;
            }
            *piVar1 = *piVar1 + _popChangeFearFactor;
            iVar4 = *piVar1;
            DAT_GameState.playerDataArray[_playerID].popularityChangeFearFactorBased =
                 _popChangeFearFactor;
            if ((int)_popChangeFearFactor < (int)local_10) {
              local_c = 8;
            }
            sVar3 = DAT_GameState.playerDataArray[_playerID].someCount48;
            if (sVar3 == 0) {
              DAT_GameState.playerDataArray[_playerID].someCount54 = 0;
              DAT_GameState.playerDataArray[_playerID].someCount60 = 0;
            }
            else {
              DAT_GameState.playerDataArray[_playerID].someCount48 = sVar3 + -1;
              iVar5 = DAT_GameState.playerDataArray[_playerID].someCount60;
              if (iVar5 != 0) {
                DAT_GameState.playerDataArray[_playerID].someCount60 = iVar5 + 1;
              }
              iVar5 = DAT_GameState.playerDataArray[_playerID].someCount60;
              if (iVar5 < 1) {
                *piVar1 = iVar4 + -0x96;
                    /* 150 */
                DAT_GameState.playerDataArray[_playerID].someCount54 = -0x96;
              }
              else if (iVar5 < 6) {
                *piVar1 = iVar4 + -0x7d;
                    /* 125 */
                DAT_GameState.playerDataArray[_playerID].someCount54 = -0x7d;
              }
              else if (iVar5 < 0xb) {
                *piVar1 = iVar4 + -100;
                DAT_GameState.playerDataArray[_playerID].someCount54 = -100;
              }
              else if (iVar5 < 0x10) {
                *piVar1 = iVar4 + -0x4b;
                DAT_GameState.playerDataArray[_playerID].someCount54 = -0x4b;
              }
              else if (iVar5 < 0x15) {
                *piVar1 = iVar4 + -0x32;
                DAT_GameState.playerDataArray[_playerID].someCount54 = -0x32;
              }
              else {
                    /* 25 or 0 */
                uVar8 = (0x19 < iVar5) - 1 & 0xffffffe7;
                *piVar1 = iVar4 + uVar8;
                DAT_GameState.playerDataArray[_playerID].someCount54 = (short)uVar8;
              }
            }
            sVar3 = DAT_GameState.playerDataArray[_playerID].someCount49;
            if (sVar3 == 0) {
              DAT_GameState.playerDataArray[_playerID].someCount55 = 0;
            }
            else {
              *piVar1 = *piVar1 + -0x4b;
              DAT_GameState.playerDataArray[_playerID].someCount49 = sVar3 + -1;
              DAT_GameState.playerDataArray[_playerID].someCount55 = -0x4b;
            }
            sVar3 = DAT_GameState.playerDataArray[_playerID].someCount50;
            if (sVar3 == 0) {
              DAT_GameState.playerDataArray[_playerID].someCount56 = 0;
            }
            else {
              *piVar1 = *piVar1 + -0x7d;
              DAT_GameState.playerDataArray[_playerID].someCount50 = sVar3 + -1;
              DAT_GameState.playerDataArray[_playerID].someCount56 = -0x7d;
            }
            sVar3 = DAT_GameState.playerDataArray[_playerID].someCount51;
            if (sVar3 == 0) {
              DAT_GameState.playerDataArray[_playerID].someCount57 = 0;
            }
            else {
              *piVar1 = *piVar1 + -0x32;
              DAT_GameState.playerDataArray[_playerID].someCount51 = sVar3 + -1;
              DAT_GameState.playerDataArray[_playerID].someCount57 = -0x32;
            }
            sVar3 = DAT_GameState.playerDataArray[_playerID].someCount52;
            if (sVar3 == 0) {
              DAT_GameState.playerDataArray[_playerID].someCount58 = 0;
            }
            else {
              *piVar1 = *piVar1 + 200;
              DAT_GameState.playerDataArray[_playerID].someCount52 = sVar3 + -1;
              DAT_GameState.playerDataArray[_playerID].someCount58 = 200;
            }
            sVar3 = DAT_GameState.playerDataArray[_playerID].someCount53;
            if (sVar3 == 0) {
              DAT_GameState.playerDataArray[_playerID].someCount59 = 0;
            }
            else {
              *piVar1 = *piVar1 + 0x32;
              DAT_GameState.playerDataArray[_playerID].someCount53 = sVar3 + -1;
              DAT_GameState.playerDataArray[_playerID].someCount59 = 0x32;
            }
            iVar4 = *piVar1;
            DAT_GameState.playerDataArray[_playerID].someCount40 = local_c;
            if (iVar4 < 0) {
              *piVar1 = 0;
            }
            if (10000 < *piVar1) {
              *piVar1 = 10000;
            }
            iVar4 = DAT_GameState.playerDataArray[_playerID].storedPopularityPercent;
            iVar5 = *piVar1;
            if (iVar5 < iVar4) {
              if (((iVar5 + 500 < (int)DAT_GameState.playerDataArray[_playerID].someCount44) &&
                  (3 < DAT_GameState.playerDataArray[_playerID].currentPopulation)) &&
                 (DAT_GameState.playerDataArray[_playerID].field25_0x40 == 0)) {
                iVar4 = *piVar1;
                DAT_GameState.playerDataArray[_playerID].field25_0x40 = 1;
                DAT_GameState.playerDataArray[_playerID].someCount44 = (short)iVar4;
                if ((_playerID == DAT_GameSynchronyState.currentPlayerSlotID) &&
                   (BVar7 = Audio::MSS::SoundSystem::shouldSoundXNotBePlaying(&DAT_SoundSystemState)
                   , BVar7 == FALSE)) {
                  speechID = SEID_POP_FALLING;
LAB_0045bf23:
                  Audio::SFX::SFXState::playSpeechSFX(&DAT_SFXState,speechID);
                }
              }
            }
            else if ((((iVar4 < iVar5) &&
                      ((int)DAT_GameState.playerDataArray[_playerID].someCount44 < iVar5 + -500)) &&
                     (3 < DAT_GameState.playerDataArray[_playerID].currentPopulation)) &&
                    (DAT_GameState.playerDataArray[_playerID].field25_0x40 == 1)) {
              DAT_GameState.playerDataArray[_playerID].field25_0x40 = 0;
              DAT_GameState.playerDataArray[_playerID].someCount44 = (short)*piVar1;
              if ((_playerID == DAT_GameSynchronyState.currentPlayerSlotID) &&
                 (BVar7 = Audio::MSS::SoundSystem::shouldSoundXNotBePlaying(&DAT_SoundSystemState),
                 BVar7 == FALSE)) {
                speechID = SEID_POP_RISING;
                goto LAB_0045bf23;
              }
            }
          }
        }
      }
      _playerID = _playerID + 1;
    } while (_playerID < 9);
  }
  return;
}

