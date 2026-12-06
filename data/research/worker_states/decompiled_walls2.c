
// ================= _HoldStrong::Map::Buildings::BuildingsState::getBuildingCost @ 0040c5f0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Buildings::BuildingsState::getBuildingCost
          (BuildingsState *this,MappersEnum commandBuildingType,int *pStone,int *pGold)

{
  int extraout_ECX;
  int iVar1;
  longlong lVar2;
  
                    /* This function seems to neither dirty ECX nor EDX, which might cause issues,
                       because the compiler knew it, but ghidra does not get it.
                       -TheRedDaemon */
  lVar2 = convertCommandBuildingTypeToBuildingType(commandBuildingType);
  iVar1 = (int)((ulonglong)lVar2 >> 0x20);
                    /* Types of the extraouts are guessed based on the code at the moment.
                       -TheRedDaemon */
  *pStone = *(int *)(extraout_ECX + 0x18c7d8 + (int)lVar2 * 0x14);
  *pGold = *(int *)(extraout_ECX + (int)lVar2 * 0x14 + 0x18c7e4);
  if (lVar2 < 0x16600000000) {
    if (iVar1 == 0x165) {
      *pGold = *(int *)(extraout_ECX + 0x18cc1c);
    }
    else {
      switch(iVar1) {
      case 0x62:
      case 0x94:
        *pGold = 5;
        return;
      case 99:
        *pGold = 2;
        return;
      case 0x6a:
      case 0x115:
        *pGold = 1;
        return;
      case 0xd2:
        *pGold = *(int *)(extraout_ECX + 0x18ce9c);
        return;
      case 0xd3:
        *pGold = *(int *)(extraout_ECX + 0x18ceb0);
        return;
      case 0x10e:
        *pGold = 0xc;
        return;
      case 0x10f:
        *pGold = 8;
        return;
      case 0x110:
      case 0x111:
      case 0x112:
      case 0x11e:
        *pGold = 0x14;
        return;
      case 0x113:
      case 0x114:
        *pGold = 0x28;
        return;
      case 0x116:
        *pGold = 0x1e;
        return;
      case 0x118:
        *pGold = 10;
        return;
      case 0x119:
        *pGold = *(int *)(extraout_ECX + 0x18ce24);
        return;
      case 0x11a:
        *pGold = *(int *)(extraout_ECX + 0x18ce38);
        return;
      case 0x11b:
        *pGold = *(int *)(extraout_ECX + 0x18ce60);
        return;
      case 0x11c:
        *pGold = *(int *)(extraout_ECX + 0x18ce4c);
        return;
      case 0x11d:
        *pGold = *(int *)(extraout_ECX + 0x18ce74);
        return;
      }
    }
  }
  return;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::processWallBuildingLoss @ 0041c190 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Buildings::BuildingsState::processWallBuildingLoss
          (BuildingsState *this,int playerID,int highCount,int lowCount,int zero)

{
  byte *pbVar1;
  uint uVar2;
  int amount;
  
  if ((DAT_GameCore.solitaryAllBuildingsAreFree == FALSE) && (DAT_GameCore.gameMode_2 != GM_EDITOR))
  {
    if (DAT_GameCore.gameMode_2 == GM_SIEGE_THAT) {
      DAT_TileMapState.wallPlacementCost = highCount;
      processResourceLoss(&DAT_BuildingsState,playerID,RT_STONE,highCount,zero);
      return;
    }
    pbVar1 = &DAT_GameState.playerDataArray[playerID].partialStoneCounter;
                    /* total amount is the amount of low wall tiles, the amount of high wall tiles,
                       and the part we should have added last time but wasnt processed because
                       actual cost is divided by 4 */
    uVar2 = lowCount + highCount * 2 + *(int *)pbVar1;
    if (zero == 0) {
      *(uint *)pbVar1 = uVar2 & 3;
    }
                    /* fullAmount / 4 (signed division) */
    amount = (int)(uVar2 + ((int)uVar2 >> 0x1f & 3U)) >> 2;
    DAT_TileMapState.wallPlacementCost = amount;
    processResourceLoss(&DAT_BuildingsState,playerID,RT_STONE,amount,zero);
    if (((playerID == DAT_GameSynchronyState.currentPlayerSlotID) && (zero == 0)) && (amount != 0))
    {
      DAT_WallAndPitchState.flag = zero;
      DAT_WallAndPitchState.counter = amount;
    }
  }
  return;
}


// ================= _HoldStrong::Game::GameStateStructures::getWallTilesThatCanBeBuilt @ 00457e80 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Game::GameStateStructures::getWallTilesThatCanBeBuilt
          (GameStateStructures *this,int playerID,int wallMaterial)

{
  int iVar1;
  int iVar2;
  
  if ((DAT_GameCore.solitaryAllBuildingsAreFree == FALSE) && (DAT_GameCore.gameMode_2 != GM_EDITOR))
  {
    if (DAT_GameCore.gameMode_2 == GM_SIEGE_THAT) {
      return DAT_GameState.playerDataArray[playerID].startResources[4];
    }
    if (wallMaterial == 4) {
      iVar2 = DAT_GameState.playerDataArray[playerID].currentResources[4];
      iVar1 = *(int *)&DAT_GameState.playerDataArray[playerID].partialStoneCounter;
    }
    else {
      if (wallMaterial != 2) {
        return 0;
      }
      iVar2 = DAT_GameState.playerDataArray[playerID].currentResources[2];
                    /* this is the only leftover of the partial wood stuff from SH1 */
      iVar1 = *(int *)&DAT_GameState.playerDataArray[playerID].partialWoodCounter;
    }
    iVar2 = iVar2 * 2;
    if (iVar1 != 0) {
      iVar2 = iVar2 + -1;
    }
    if (0xfa < iVar2) {
      return 0xfa;
    }
  }
  else {
    iVar2 = 100;
  }
  return iVar2;
}


// ================= _HoldStrong::Map::TileMapState::hasOnlyTowerNeighborsNoWalls @ 004f8900 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

BOOLEnum __thiscall
_HoldStrong::Map::TileMapState::hasOnlyTowerNeighborsNoWalls(TileMapState *this,int tile,int y)

{
  int iVar1;
  int iVar2;
  
  iVar2 = 0;
  iVar1 = 0;
  if ((DAT_TileMapState.LogicLayer[DAT_TileMapState.directionTranslationMatrix[y][0] + tile] &
      0x10000U) == 0) {
    if ((DAT_TileMapState.LogicLayer[DAT_TileMapState.directionTranslationMatrix[y][0] + tile] &
        0x100U) != 0) {
      iVar1 = 1;
    }
  }
  else {
    iVar2 = 1;
  }
  if ((DAT_TileMapState.LogicLayer[DAT_TileMapState.directionTranslationMatrix[y][2] + tile] &
      0x10000U) == 0) {
    if ((DAT_TileMapState.LogicLayer[DAT_TileMapState.directionTranslationMatrix[y][2] + tile] &
        0x100U) != 0) {
      iVar1 = iVar1 + 1;
    }
  }
  else {
    iVar2 = iVar2 + 1;
  }
  if ((DAT_TileMapState.LogicLayer[DAT_TileMapState.directionTranslationMatrix[y][4] + tile] &
      0x10000U) == 0) {
    if ((DAT_TileMapState.LogicLayer[DAT_TileMapState.directionTranslationMatrix[y][4] + tile] &
        0x100U) != 0) {
      iVar1 = iVar1 + 1;
    }
  }
  else {
    iVar2 = iVar2 + 1;
  }
  if ((DAT_TileMapState.LogicLayer[DAT_TileMapState.directionTranslationMatrix[y][6] + tile] &
      0x10000U) == 0) {
    if ((DAT_TileMapState.LogicLayer[DAT_TileMapState.directionTranslationMatrix[y][6] + tile] &
        0x100U) != 0) {
      iVar1 = iVar1 + 1;
    }
  }
  else {
    iVar2 = iVar2 + 1;
  }
  if ((iVar2 != 0) && (iVar1 == 0)) {
    return TRUE;
  }
  return FALSE;
}


// ================= _HoldStrong::Map::TileMapState::clearMoat @ 005005f0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall _HoldStrong::Map::TileMapState::clearMoat(TileMapState *this,int tile)

{
  if ((DAT_TileMapState.LogicLayer[tile] & 0x4000U) != 0) {
    clearMoatDataAtTile(&DAT_TileMapState,
                        tile - DAT_ViewportRenderState.translationMatrix
                               [DAT_ViewportRenderState.tileTranslationMatrix_YComponent[tile]].
                               addXgetTile,
                        (int)DAT_ViewportRenderState.tileTranslationMatrix_YComponent[tile]);
    DAT_TileMapState.LogicLayer[tile] = DAT_TileMapState.LogicLayer[tile] & 0xffffbfff;
  }
  return;
}

