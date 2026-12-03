
// ================= _HoldStrong::Map::Entities::UpdateFlag_1_2_4_Entity @ 00402900 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:56:35.138000 */

void _HoldStrong::Map::Entities::UpdateFlag_1_2_4_Entity(void)

{
  short sVar1;
  AIRecruitUnitChoiceInt AVar2;
  uint uVar3;
  int iVar4;
  short sVar5;
  
  uVar3 = DAT_CurrentEntityID;
  sVar5 = DAT_EntityState.entityArray[DAT_CurrentEntityID].someTracker;
  sVar1 = DAT_EntityState.entityArray[DAT_CurrentEntityID].owner;
  DAT_EntityState.entityArray[DAT_CurrentEntityID].graphicType2 =
       (int)DAT_EntityState.entityArray[DAT_CurrentEntityID].graphicType2RelatedOffset;
  if (DAT_LandscapeState.wind.countdown <=
      (int)((byte)DAT_EntityState.entityArray[uVar3].yPosition & 0x1f)) {
    sVar5 = (short)DAT_LandscapeState.wind.value;
  }
  if (((DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) &&
      (DAT_GameSynchronyState.currentPlayerFullIDArray[sVar1] == -1)) &&
     (DAT_GameSynchronyState.currentAIArray[sVar1] != 0)) {
    if (DAT_GameState.playerDataArray[sVar1].aiBuildingDestroyChoiceTracker == 0) {
      if (DAT_GameState.playerDataArray[sVar1].aiNervousActionsTracker == 0) {
        AVar2 = DAT_GameState.playerDataArray[sVar1].aiRecruitUnitChoiceState;
        sVar5 = 0;
        if (AVar2 != AIRUC_DEFENSIVE) {
          sVar5 = (AVar2 != AIRUC_RAIDING) + 1;
        }
      }
      else {
        sVar5 = 3;
      }
    }
    else {
      sVar5 = 3;
    }
  }
  DAT_EntityState.entityArray[uVar3].unkOne_1 = 3;
  switch(DAT_EntityState.entityArray[uVar3].someTracker) {
  case 0:
    iVar4 = DAT_EntityDefinedData.field61_0x1164
            [DAT_EntityState.entityArray[uVar3].unknownAnimationFrameRelated];
    break;
  case 1:
    iVar4 = DAT_EntityDefinedData.field62_0x1294
            [DAT_EntityState.entityArray[uVar3].unknownAnimationFrameRelated];
    break;
  case 3:
    DAT_EntityState.entityArray[uVar3].unkOne_1 = 1;
  case 2:
    iVar4 = DAT_EntityDefinedData.field63_0x139c
            [DAT_EntityState.entityArray[uVar3].unknownAnimationFrameRelated];
    break;
  default:
    goto switchD_004029ab_caseD_4;
  }
  if (iVar4 < 1) {
    DAT_EntityState.entityArray[uVar3].unknownAnimationFrameRelated = 0;
    DAT_EntityState.entityArray[uVar3].someTracker = sVar5;
    return;
  }
  DAT_EntityState.entityArray[uVar3].graphicType2 =
       DAT_EntityState.entityArray[uVar3].graphicType2 + iVar4 + -1;
switchD_004029ab_caseD_4:
  return;
}


// ================= _HoldStrong::Map::Entities::UpdateFlag3Entity @ 00402a20 =================

/* decompilerscript: committed: 2025-01-30 21:56:35.138000 */

void _HoldStrong::Map::Entities::UpdateFlag3Entity(void)

{
  uint uVar1;
  int iVar2;
  
  uVar1 = DAT_CurrentEntityID;
  DAT_EntityState.entityArray[DAT_CurrentEntityID].graphicType2 =
       (int)DAT_EntityState.entityArray[DAT_CurrentEntityID].graphicType2RelatedOffset;
  if (DAT_LandscapeState.wind.countdown <=
      (int)((byte)DAT_EntityState.entityArray[uVar1].yPosition & 0x1f)) {
    DAT_EntityState.entityArray[uVar1].rng_2 = (short)DAT_LandscapeState.wind.value;
  }
  iVar2 = (int)DAT_EntityState.entityArray[uVar1].someTracker;
  if (iVar2 == 0) {
    iVar2 = DAT_EntityDefinedData.field64_0x15dc
            [DAT_EntityState.entityArray[uVar1].unknownAnimationFrameRelated];
  }
  else {
    if (1 < iVar2 - 1U) {
      return;
    }
    iVar2 = DAT_EntityDefinedData.field65_0x17a4
            [DAT_EntityState.entityArray[uVar1].unknownAnimationFrameRelated];
  }
  if (0 < iVar2) {
    DAT_EntityState.entityArray[uVar1].graphicType2 =
         DAT_EntityState.entityArray[uVar1].graphicType2 + iVar2 + -1;
    return;
  }
  DAT_EntityState.entityArray[uVar1].unknownAnimationFrameRelated = 0;
  DAT_EntityState.entityArray[uVar1].someTracker = DAT_EntityState.entityArray[uVar1].rng_2;
  return;
}


// ================= _HoldStrong::Map::Entities::UpdateHeadsOnSpikesEntity @ 00405c00 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Map::Entities::UpdateHeadsOnSpikesEntity(void)

{
  short *psVar1;
  short sVar2;
  short sVar3;
  uint uVar4;
  int iVar5;
  
  uVar4 = DAT_CurrentEntityID;
  DAT_EntityState.entityArray[DAT_CurrentEntityID].graphicType2 =
       DAT_EntityState.entityArray[DAT_CurrentEntityID].rng_1 + 1;
  psVar1 = &DAT_EntityState.entityArray[uVar4].rng_2;
  *psVar1 = *psVar1 + -1;
  if (DAT_EntityState.entityArray[uVar4].rng_2 == 0) {
    iVar5 = (int)SEC_RNG.currentNumber2;
    DAT_EntityState.entityArray[uVar4].rng_2 = SEC_RNG.currentNumber2 % 500 + 300;
    sVar2 = DAT_EntityState.entityArray[uVar4].xPosition;
    sVar3 = DAT_EntityState.entityArray[uVar4].yPosition;
    Random::RNG::nextRandomNumber2(&SEC_RNG);
    EntityState::spawnProjectileEntity
              (&DAT_EntityState,0,(int)DAT_EntityState.entityArray[DAT_CurrentEntityID].owner,0,
               (int)DAT_EntityState.entityArray[DAT_CurrentEntityID].microX,
               (int)DAT_EntityState.entityArray[DAT_CurrentEntityID].microY,
               DAT_EntityState.entityArray[DAT_CurrentEntityID].height + 0x32,
               (sVar2 + -0x32 + iVar5 % 100) * 8,(sVar3 + -0x32 + (iVar5 >> 8) % 100) * 8,0xfa,0x1c,
               0);
  }
  return;
}


// ================= _HoldStrong::Global::UpdateBadBuildingGallows @ 00418530 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBadBuildingGallows(void)

{
  byte bVar1;
  short sVar2;
  uint uVar3;
  int buildingID;
  
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field66_0xbe = 0;
  Map::Buildings::BuildingsState::updateBuildingSignpostCounter(&DAT_BuildingsState,buildingID,1);
  uVar3 = DAT_GameState.playerDataArray[sVar2].fearFactorLevel;
  if ((int)uVar3 < -2) {
    DAT_BuildingsState.buildings[buildingID].renderAnimation = 1;
  }
  else {
    DAT_BuildingsState.buildings[buildingID].renderAnimation = 0;
    if (0x7fffffff < uVar3) {
      DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 1;
      goto LAB_004185ad;
    }
  }
  DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 0;
LAB_004185ad:
  DAT_BuildingsState.buildings[buildingID].spriteOffetX = -0x23;
  DAT_BuildingsState.buildings[buildingID].spriteOffetY = -0x6d;
  bVar1 = DAT_BuildingDefinedData.field158_0x75fc
          [DAT_BuildingsState.buildings[buildingID].animationIndex];
  DAT_BuildingsState.buildings[buildingID].animationFrame = (int)(char)bVar1;
  if ((char)bVar1 < 1) {
    DAT_BuildingsState.buildings[buildingID].animationIndex = 0;
    DAT_BuildingsState.buildings[buildingID].animationFrame = 1;
  }
  if (DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive !=
      DAT_BuildingsState.buildings[buildingID].oldVisualActiveState) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  return;
}


// ================= _HoldStrong::Global::UpdateBadBuildingStocks @ 00418640 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBadBuildingStocks(void)

{
  byte bVar1;
  short sVar2;
  int iVar3;
  
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar3 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].playerColorUnk = 0;
  DAT_BuildingsState.buildings[iVar3].field66_0xbe = 0;
  Map::Buildings::BuildingsState::updateBuildingSignpostCounter(&DAT_BuildingsState,iVar3,1);
  DAT_BuildingsState.buildings[iVar3].renderAnimation =
       (ushort)(DAT_GameState.playerDataArray[sVar2].fearFactorLevel < -1);
  bVar1 = DAT_BuildingDefinedData.field159_0x7624
          [DAT_BuildingsState.buildings[iVar3].animationIndex];
  DAT_BuildingsState.buildings[iVar3].animationFrame = (int)(char)bVar1;
  if ((char)bVar1 < 1) {
    DAT_BuildingsState.buildings[iVar3].animationIndex = 0;
    DAT_BuildingsState.buildings[iVar3].animationFrame = 1;
  }
  if ((((DAT_BuildingsState.buildings[iVar3].animationActive != 0) &&
       (DAT_GameCore.currentMenuViewType == MVT_BUILDING_AND_STATUS_MENU)) &&
      (DAT_GameCore.activeMenuTab.tabType == BASMTT_STOCKS)) &&
     ((iVar3 == DAT_BuildingsState.menuSelectedBuildingID &&
      (DAT_BuildingsState.buildings[iVar3].animationIndex == 5)))) {
    Audio::SFX::SFXState::playSFXAtLocation
              (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar3].x,
               (int)(short)DAT_BuildingsState.buildings[iVar3].y,FX_STOCKS);
  }
  return;
}


// ================= _HoldStrong::Global::UpdateGoodBuildingMaypole @ 00418740 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateGoodBuildingMaypole(void)

{
  int *piVar1;
  byte bVar2;
  short sVar3;
  int iVar4;
  int iVar5;
  
  iVar4 = DAT_CurrentBuildingID;
  sVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].playerColorUnk =
       DAT_BuildingsState.buildings[DAT_CurrentBuildingID].fireRelatedRNG1 % 9;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar4);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar4 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field66_0xbe = 0;
  Map::Buildings::BuildingsState::updateBuildingSignpostCounter(&DAT_BuildingsState,iVar4,1);
  DAT_BuildingsState.buildings[iVar4].renderAnimation =
       (ushort)(0 < DAT_GameState.playerDataArray[sVar3].fearFactorLevel);
  DAT_BuildingsState.buildings[iVar4].spriteOffetX = -0x23;
  DAT_BuildingsState.buildings[iVar4].spriteOffetY = -0x4f;
  if (DAT_GameState.playerDataArray[sVar3].popularity <
      (int)((DAT_BuildingsState.buildings[iVar4].fireRelatedRNG1 & 0xffU) + 5000)) {
    iVar5 = (char)DAT_BuildingDefinedData.field168_0x79c4
                  [DAT_BuildingsState.buildings[iVar4].animationIndex] + 0x20;
    DAT_BuildingsState.buildings[iVar4].animationFrame = iVar5;
    if (iVar5 < 0x21) {
      DAT_BuildingsState.buildings[iVar4].animationIndex = 0;
      DAT_BuildingsState.buildings[iVar4].animationFrame = 0x21;
      return;
    }
  }
  else {
    bVar2 = DAT_BuildingDefinedData.field167_0x7974
            [DAT_BuildingsState.buildings[iVar4].animationIndex];
    DAT_BuildingsState.buildings[iVar4].animationFrame = (int)(char)bVar2;
    if ((char)bVar2 < 1) {
      piVar1 = &DAT_BuildingsState.buildings[iVar4].field13_0x28;
      *piVar1 = *piVar1 + 1;
      DAT_BuildingsState.buildings[iVar4].animationIndex = 0;
      DAT_BuildingsState.buildings[iVar4].animationFrame = 1;
      if ((DAT_BuildingsState.buildings[iVar4].field13_0x28 & 7) == 0) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar4].x,
                   (int)(short)DAT_BuildingsState.buildings[iVar4].y,FX_MAYPOLE);
      }
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateGoodBuildingGarden @ 00418880 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateGoodBuildingGarden(void)

{
  int buildingID;
  
  buildingID = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,buildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  return;
}


// ================= _HoldStrong::Global::UpdateBadBuildingCessPitOrDancingBearUnk @ 00418f70 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBadBuildingCessPitOrDancingBearUnk(void)

{
  int iVar1;
  
  iVar1 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar1].displayOwnerFlag = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateBadBuildingBurningStake @ 00418f90 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBadBuildingBurningStake(void)

{
  short sVar1;
  int iVar2;
  int iVar3;
  
  iVar2 = DAT_CurrentBuildingID;
  sVar1 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].playerColorUnk = 0;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar2);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar3 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].displayOwnerFlag = 0;
  DAT_BuildingsState.buildings[iVar3].field66_0xbe = 0;
  Map::Buildings::BuildingsState::updateBuildingSignpostCounter(&DAT_BuildingsState,iVar3,1);
  iVar2 = DAT_GameState.playerDataArray[sVar1].fearFactorLevel;
  DAT_BuildingsState.buildings[iVar3].renderAnimation = (ushort)(iVar2 < -4);
  if (iVar2 < -4) {
    DAT_BuildingsState.buildings[iVar3].animationFrame =
         (int)(char)DAT_BuildingDefinedData.field163_0x778c
                    [DAT_BuildingsState.buildings[iVar3].animationIndex];
  }
  if (DAT_BuildingsState.buildings[iVar3].animationFrame < 1) {
    DAT_BuildingsState.buildings[iVar3].animationIndex = 0;
    DAT_BuildingsState.buildings[iVar3].animationFrame = 1;
  }
  if ((((DAT_BuildingsState.buildings[iVar3].animationActive != 0) &&
       (DAT_GameCore.currentMenuViewType == MVT_BUILDING_AND_STATUS_MENU)) &&
      (DAT_GameCore.activeMenuTab.tabType == BASMTT_BURNINGSTAKE)) &&
     (iVar3 == DAT_BuildingsState.menuSelectedBuildingID)) {
    if (DAT_BuildingsState.buildings[iVar3].animationIndex == 0x2f) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar3].x,
                 (int)(short)DAT_BuildingsState.buildings[iVar3].y,FX_WITCH_BURN);
      iVar3 = DAT_CurrentBuildingID;
    }
    if (DAT_BuildingsState.buildings[iVar3].animationIndex == 0x31) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar3].x,
                 (int)(short)DAT_BuildingsState.buildings[iVar3].y,FX_WITCH_SCREAM);
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateBadBuildingGibbet @ 004190d0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBadBuildingGibbet(void)

{
  byte bVar1;
  short sVar2;
  int iVar3;
  
  iVar3 = DAT_CurrentBuildingID;
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].playerColorUnk =
       DAT_BuildingsState.buildings[DAT_CurrentBuildingID].fireRelatedRNG1 % 9;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar3);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar3 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].displayOwnerFlag = 0;
  DAT_BuildingsState.buildings[iVar3].field66_0xbe = 0;
  Map::Buildings::BuildingsState::updateBuildingSignpostCounter(&DAT_BuildingsState,iVar3,1);
  DAT_BuildingsState.buildings[iVar3].renderAnimation =
       (ushort)(DAT_GameState.playerDataArray[sVar2].fearFactorLevel < -3);
  bVar1 = DAT_BuildingDefinedData.field162_0x7768
          [DAT_BuildingsState.buildings[iVar3].animationIndex];
  DAT_BuildingsState.buildings[iVar3].animationFrame = (int)(char)bVar1;
  if ((char)bVar1 < 1) {
    DAT_BuildingsState.buildings[iVar3].animationIndex = 0;
    DAT_BuildingsState.buildings[iVar3].animationFrame = 1;
  }
  return;
}


// ================= _HoldStrong::Global::UpdateBadBuildingDungeon @ 00419190 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBadBuildingDungeon(void)

{
  byte bVar1;
  short sVar2;
  int iVar3;
  int buildingID;
  
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].playerColorUnk = 0;
  DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 0;
  DAT_BuildingsState.buildings[buildingID].field66_0xbe = 0;
  Map::Buildings::BuildingsState::updateBuildingSignpostCounter(&DAT_BuildingsState,buildingID,1);
  iVar3 = DAT_GameState.playerDataArray[sVar2].fearFactorLevel;
  if (iVar3 < -3) {
    DAT_BuildingsState.buildings[buildingID].renderAnimation = 1;
    DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 1;
  }
  else {
    DAT_BuildingsState.buildings[buildingID].renderAnimation = 0;
    if (iVar3 < -1) {
      DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 1;
    }
    else {
      DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 0;
    }
  }
  bVar1 = DAT_BuildingDefinedData.field160_0x766c
          [DAT_BuildingsState.buildings[buildingID].animationIndex];
  DAT_BuildingsState.buildings[buildingID].animationFrame = (int)(char)bVar1;
  if ((char)bVar1 < 1) {
    DAT_BuildingsState.buildings[buildingID].animationIndex = 0;
    DAT_BuildingsState.buildings[buildingID].animationFrame = 1;
  }
  if (DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive !=
      DAT_BuildingsState.buildings[buildingID].oldVisualActiveState) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  return;
}


// ================= _HoldStrong::Global::UpdateBadBuildingStretchingRack @ 00419290 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBadBuildingStretchingRack(void)

{
  byte bVar1;
  short sVar2;
  int iVar3;
  
  iVar3 = DAT_CurrentBuildingID;
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].playerColorUnk = 0;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar3);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar3 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].displayOwnerFlag = 0;
  DAT_BuildingsState.buildings[iVar3].field66_0xbe = 0;
  Map::Buildings::BuildingsState::updateBuildingSignpostCounter(&DAT_BuildingsState,iVar3,1);
  DAT_BuildingsState.buildings[iVar3].renderAnimation =
       (ushort)(DAT_GameState.playerDataArray[sVar2].fearFactorLevel < -2);
  bVar1 = DAT_BuildingDefinedData.field164_0x77e4
          [DAT_BuildingsState.buildings[iVar3].animationIndex];
  DAT_BuildingsState.buildings[iVar3].animationFrame = (int)(char)bVar1;
  if ((char)bVar1 < 1) {
    DAT_BuildingsState.buildings[iVar3].animationIndex = 0;
    DAT_BuildingsState.buildings[iVar3].animationFrame = 1;
  }
  return;
}


// ================= _HoldStrong::Global::UpdateBadBuildingRackFlogging @ 00419340 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBadBuildingRackFlogging(void)

{
  int buildingID;
  
  buildingID = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 0;
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,buildingID);
  return;
}


// ================= _HoldStrong::Global::UpdateBadBuildingChoppingBlock @ 00419370 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBadBuildingChoppingBlock(void)

{
  int *piVar1;
  byte bVar2;
  short sVar3;
  int iVar4;
  int iVar5;
  
  iVar5 = DAT_CurrentBuildingID;
  sVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].playerColorUnk = 0;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar5);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar5 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar5].field66_0xbe = 0;
  piVar1 = &DAT_BuildingsState.buildings[iVar5].field28_0x58;
  *piVar1 = *piVar1 + 1;
  if (1 < DAT_BuildingsState.buildings[iVar5].field28_0x58) {
    iVar4 = DAT_GameState.playerDataArray[sVar3].fearFactorLevel;
    DAT_BuildingsState.buildings[iVar5].field28_0x58 = 0;
    DAT_BuildingsState.buildings[iVar5].displayOwnerFlag = (uint)(iVar4 < -3);
    piVar1 = &DAT_BuildingsState.buildings[iVar5].campgroundVclock;
    *piVar1 = *piVar1 + 1;
    bVar2 = DAT_BuildingDefinedData.field165_0x7884
            [DAT_BuildingsState.buildings[iVar5].campgroundVclock];
    DAT_BuildingsState.buildings[iVar5].field20_0x38 = (int)(char)bVar2;
    if ((char)bVar2 < 1) {
      DAT_BuildingsState.buildings[iVar5].campgroundVclock = 0;
      DAT_BuildingsState.buildings[iVar5].field20_0x38 = 1;
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateBadBuildingDunkingStool @ 00419420 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBadBuildingDunkingStool(void)

{
  byte bVar1;
  short sVar2;
  int buildingID;
  
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].playerColorUnk = 0;
  DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 0;
  DAT_BuildingsState.buildings[buildingID].field66_0xbe = 0;
  Map::Buildings::BuildingsState::updateBuildingSignpostCounter(&DAT_BuildingsState,buildingID,1);
  if (DAT_GameState.playerDataArray[sVar2].fearFactorLevel < -4) {
    DAT_BuildingsState.buildings[buildingID].renderAnimation = 1;
    DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 1;
  }
  else {
    DAT_BuildingsState.buildings[buildingID].renderAnimation = 0;
    DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 0;
  }
  bVar1 = DAT_BuildingDefinedData.field161_0x76bc
          [DAT_BuildingsState.buildings[buildingID].animationIndex];
  DAT_BuildingsState.buildings[buildingID].animationFrame = (int)(char)bVar1;
  if ((char)bVar1 < 1) {
    DAT_BuildingsState.buildings[buildingID].animationIndex = 0;
    DAT_BuildingsState.buildings[buildingID].animationFrame = 1;
  }
  if ((((DAT_BuildingsState.buildings[buildingID].animationActive != 0) &&
       (DAT_GameCore.currentMenuViewType == MVT_BUILDING_AND_STATUS_MENU)) &&
      (DAT_GameCore.activeMenuTab.tabType == BASMTT_DUNKINGSTOOL)) &&
     (buildingID == DAT_BuildingsState.menuSelectedBuildingID)) {
    if (DAT_BuildingsState.buildings[buildingID].animationIndex == 4) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                 (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_WH_DUNK);
      buildingID = DAT_CurrentBuildingID;
    }
    if (DAT_BuildingsState.buildings[buildingID].animationIndex == 0x22) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                 (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_WH_BREATH1);
      buildingID = DAT_CurrentBuildingID;
    }
    if (DAT_BuildingsState.buildings[buildingID].animationIndex == 0x48) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                 (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_WH_BREATH2);
      buildingID = DAT_CurrentBuildingID;
    }
    if (DAT_BuildingsState.buildings[buildingID].animationIndex == 0x68) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                 (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_WH_LIFT);
      buildingID = DAT_CurrentBuildingID;
    }
  }
  if (DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive !=
      DAT_BuildingsState.buildings[buildingID].oldVisualActiveState) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  return;
}


// ================= _HoldStrong::Global::UpdateGoodBuildingStatue @ 00419630 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateGoodBuildingStatue(void)

{
  int iVar1;
  
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar1 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar1].displayOwnerFlag = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateGoodBuildingShrine @ 00419670 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateGoodBuildingShrine(void)

{
  int iVar1;
  
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar1 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar1].displayOwnerFlag = 0;
  DAT_BuildingsState.buildings[iVar1].someX = DAT_BuildingsState.buildings[iVar1].buildingEntryX;
  DAT_BuildingsState.buildings[iVar1].someY = DAT_BuildingsState.buildings[iVar1].buildingEntryY;
  return;
}


// ================= _HoldStrong::Global::UpdateDancingBear @ 004196d0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateDancingBear(void)

{
  byte bVar1;
  short sVar2;
  int iVar3;
  
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar3 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].displayOwnerFlag = 0;
  DAT_BuildingsState.buildings[iVar3].field66_0xbe = 0;
  Map::Buildings::BuildingsState::updateBuildingSignpostCounter(&DAT_BuildingsState,iVar3,1);
  DAT_BuildingsState.buildings[iVar3].renderAnimation =
       (ushort)(2 < DAT_GameState.playerDataArray[sVar2].fearFactorLevel);
  bVar1 = DAT_BuildingDefinedData.field169_0x7a14
          [DAT_BuildingsState.buildings[iVar3].animationIndex];
  DAT_BuildingsState.buildings[iVar3].animationFrame = (int)(char)bVar1;
  if ((char)bVar1 < 1) {
    DAT_BuildingsState.buildings[iVar3].animationIndex = 0;
    DAT_BuildingsState.buildings[iVar3].animationFrame = 1;
  }
  return;
}

