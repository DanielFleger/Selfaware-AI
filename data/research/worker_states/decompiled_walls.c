
// ================= _HoldStrong::Map::Buildings::BuildingsState::subtractPitchAndMoatFromStartingGoldInSiegeThatMode @ 0040c9f0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Buildings::BuildingsState::subtractPitchAndMoatFromStartingGoldInSiegeThatMode
          (BuildingsState *this)

{
  int *piVar1;
  int iVar2;
  int iVar3;
  short *psVar4;
  int iVar5;
  int local_8;
  int local_4;
  
  if (DAT_GameCore.gameMode_2 == GM_SIEGE_THAT) {
    iVar5 = 0;
    psVar4 = &DAT_TileMapState.pitchDitches[2].owner;
    do {
      if (psVar4[-10] != 0) {
        iVar5 = iVar5 + 1;
      }
      if (*psVar4 != 0) {
        iVar5 = iVar5 + 1;
      }
      if (psVar4[10] != 0) {
        iVar5 = iVar5 + 1;
      }
      psVar4 = psVar4 + 0x1e;
    } while ((int)psVar4 < 0x1fe5b28);
    getBuildingCost(&DAT_BuildingsState,M_MAPPER_MOAT,&local_4,&local_8);
    iVar3 = DAT_TileMapState.moatTileCount;
    iVar2 = DAT_GameSynchronyState.currentPlayerSlotID;
    piVar1 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
             startResources + 0xf;
    *piVar1 = *piVar1 - (DAT_TileMapState.moatTileCount -
                        DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                        moatTileCount) * local_8;
    getBuildingCost(&DAT_BuildingsState,M_MAPPER_PITCH_DITCH,&local_4,&local_8);
    piVar1 = DAT_GameState.playerDataArray[iVar2].startResources + 0xf;
    *piVar1 = *piVar1 - (iVar5 - DAT_GameState.playerDataArray[iVar2].pitchDitchTileCount) * local_8
    ;
    DAT_GameState.playerDataArray[iVar2].pitchDitchTileCount = (short)iVar5;
    DAT_GameState.playerDataArray[iVar2].moatTileCount = (short)iVar3;
  }
  return;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::hasEnoughGoldForMoat @ 0040cac0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

uint __thiscall
_HoldStrong::Map::Buildings::BuildingsState::hasEnoughGoldForMoat(BuildingsState *this)

{
  int _pGold;
  int local_4;
  
  getBuildingCost(&DAT_BuildingsState,M_MAPPER_MOAT,&local_4,&_pGold);
  return (uint)(((DAT_TileMapState.moatTileCount -
                 DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                 moatTileCount) + 1) * _pGold <=
               DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
               startResources[0xf]);
}


// ================= _HoldStrong::UI::MenuItemActionHandler_InGameMenu_TriggerPlaceWallCommand @ 00437ed0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::MenuItemActionHandler_InGameMenu_TriggerPlaceWallCommand(void)

{
  if ((((DAT_GameSynchronyState.syncStatus == 0) && (DAT_GameSynchronyState.saveRelated == 0)) &&
      ((DAT_TileMapState.currentMapperCommand == M_MAPPER_WALL ||
       (((DAT_TileMapState.currentMapperCommand == M_MAPPER_WOODWALL ||
         (DAT_TileMapState.currentMapperCommand == M_MAPPER_STAIR)) ||
        (DAT_TileMapState.currentMapperCommand == M_MAPPER_CRENAL)))))) &&
     (DAT_ViewportRenderState.viewportState.field0_0x0 != 0)) {
    DAT_MouseState.field68_0x1dc = 1000;
    if (DAT_TileMapState.flatViewToggleValue1 == 0) {
                    /* set up currently hovering x and y */
      _HoldStrong::Rendering::ViewportRenderState::setupMouseTileXY();
    }
    else {
      _HoldStrong::Rendering::ViewportRenderState::setupMouseTileXY2();
    }
    if (DAT_MouseState.leftClickStart == 0) {
      if ((DAT_MouseState.draggingStopped == FALSE) && (DAT_MouseState.leftClickState == FALSE)) {
        if (DAT_ScrollingHandler.isScrolling_0x0 != FALSE) {
          return;
        }
        DAT_TileMapState.dragStartX = DAT_ViewportRenderState.viewportState.mouseTileX;
        DAT_TileMapState.dragStartY = DAT_ViewportRenderState.viewportState.mouseTileY;
        DAT_TileMapState.dragEndX = DAT_ViewportRenderState.viewportState.mouseTileX;
        DAT_TileMapState.dragEndY = DAT_ViewportRenderState.viewportState.mouseTileY;
      }
      else {
        DAT_TileMapState.dragEndX = DAT_ViewportRenderState.viewportState.mouseTileX;
        DAT_TileMapState.dragEndY = DAT_ViewportRenderState.viewportState.mouseTileY;
      }
    }
    else {
      DAT_TileMapState.dragStartX = DAT_ViewportRenderState.viewportState.mouseTileX;
      DAT_TileMapState.dragStartY = DAT_ViewportRenderState.viewportState.mouseTileY;
    }
    DAT_TileMapState.buildingPlacementFailReason = BFRE_DEFAULT_CANT_PLACE_THAT_THERE;
    DAT_TileMapState.wallPlacementCost = 0;
    DAT_TileMapState.constructionTileCount =
         Game::GameStateStructures::getWallTilesThatCanBeBuilt
                   (&DAT_GameState,DAT_GameSynchronyState.currentPlayerSlotID,4);
    Map::TileMapState::validateWallBuildPath
              (&DAT_TileMapState,DAT_GameSynchronyState.currentPlayerSlotID,
               DAT_TileMapState.dragStartX,DAT_TileMapState.dragStartY,DAT_TileMapState.dragEndX,
               DAT_TileMapState.dragEndY,DAT_TileMapState.currentMapperCommand & 0xffff);
    if (DAT_MouseState.draggingStopped == FALSE) {
      DAT_TileMapState.field145_0x554980 = (uint)(DAT_MouseState.leftClickState == FALSE);
      Map::TileMapState::renderWallDragPreview
                (&DAT_TileMapState,DAT_GameSynchronyState.currentPlayerSlotID,
                 DAT_TileMapState.dragStartX,DAT_TileMapState.dragStartY,DAT_TileMapState.dragEndX,
                 DAT_TileMapState.dragEndY,DAT_TileMapState.currentMapperCommand & 0xffff);
      return;
    }
    if (DAT_TileMapState.illegalBuild == FALSE) {
      DAT_GameSynchronyState.DAT_GameCommandParam1 = DAT_TileMapState.dragStartY;
      DAT_GameSynchronyState.DAT_GameCommandParam0 = DAT_TileMapState.dragStartX;
      DAT_GameSynchronyState.DAT_GameCommandParam2 = DAT_TileMapState.dragEndX;
      DAT_GameSynchronyState.DAT_GameCommandParam4 = DAT_TileMapState.currentMapperCommand;
      DAT_GameSynchronyState.DAT_GameCommandParam3 = DAT_TileMapState.dragEndY;
      DAT_GameSynchronyState.DAT_GameCommandParam5 = DAT_TileMapState.constructionTileCount;
      Synchrony::GameSynchronyState::queueCommand(&DAT_GameSynchronyState,GCT_PLACE_WALL);
    }
    else if (DAT_TileMapState.buildingPlacementFailReason != BFRE_DEFAULT_CANT_PLACE_THAT_THERE) {
      BottomLeftTextDisplayState::setBottomLeftTextDisplayText
                (&DAT_BottomLeftTextDisplayState,1,0x4d,DAT_TileMapState.buildingPlacementFailReason
                 ,(TextMessageBLLookupStructUnion)0x0,100,6000);
      return;
    }
  }
  return;
}


// ================= _HoldStrong::UI::MenuItemActionHandler_InGameMenu_TriggerPlaceBuildingCommand @ 004451c0 =================

/* WARNING: Type propagation algorithm not settling */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "MappersEnumInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __cdecl
_HoldStrong::UI::MenuItemActionHandler_InGameMenu_TriggerPlaceBuildingCommand(int param_1,...)

{
  BuildingTypeShort BVar1;
  int iVar2;
  int iVar3;
  uint uVar4;
  DWORD DVar5;
  BOOLEnum BVar6;
  GmID GVar7;
  uint uVar8;
  GmID imageY;
  int iVar9;
  MappersEnum MVar10;
  GmID imageX;
  bool bVar11;
  int local_8;
  GmID local_4;
  
  if (DAT_GameSynchronyState.syncStatus != 0) {
    return;
  }
  if (DAT_GameSynchronyState.saveRelated != 0) {
    return;
  }
  if (DAT_GameCore.gamePausedLogical != 0) {
    return;
  }
  DAT_TileMapState.DAT_BuildingSize =
       Map::TileMapState::getBuildingSizeForCommandBuildingType
                 (&DAT_TileMapState,DAT_TileMapState.currentMapperCommand);
  if (DAT_TileMapState.DAT_BuildingSize < 0) {
    DAT_TileMapState.DAT_BuildingSize = 0;
    return;
  }
  BottomLeftTextDisplayState::setBottomLeftTextDisplayText
            (&DAT_BottomLeftTextDisplayState,2,-1,0,
             (TextMessageBLLookupStructUnion)DAT_TileMapState.currentMapperCommand,0x32,-1);
  if (DAT_ViewportRenderState.viewportState.field0_0x0 == 0) {
    return;
  }
  DAT_TileMapState.buildingPlacementFailReason = BFRE_DEFAULT_CANT_PLACE_THAT_THERE;
  if (DAT_TileMapState.flatViewToggleValue1 == 0) {
    _HoldStrong::Rendering::ViewportRenderState::setupMouseTileXY();
  }
  else {
    _HoldStrong::Rendering::ViewportRenderState::setupMouseTileXY2();
  }
  if ((DAT_MouseState.leftClickStart == 0) && (DAT_ScrollingHandler.isScrolling_0x0 != FALSE)) {
    return;
  }
  DAT_TileMapState.DAT_ClickedTileY = DAT_ViewportRenderState.viewportState.mouseTileY;
  DAT_TileMapState.DAT_ClickedTileX = DAT_ViewportRenderState.viewportState.mouseTileX;
  if (DAT_TileMapState.currentMapperCommand == M_MAPPER_MANGONEL) {
    iVar2 = DAT_ViewportRenderState.translationMatrix
            [DAT_ViewportRenderState.viewportState.mouseTileY].addXgetTile +
            DAT_ViewportRenderState.viewportState.mouseTileX;
    iVar9 = (int)(short)DAT_TileMapState.BuildingLayer[iVar2];
    if (DAT_MouseState.draggingStopped == FALSE) {
      if ((((iVar9 != 0) &&
           (DAT_BuildingsState.buildings[iVar9].owner == DAT_GameSynchronyState.currentPlayerSlotID)
           ) && ((BVar1 = DAT_BuildingsState.buildings[iVar9].buildingType, BVar1 == BT_TOWER4 ||
                 (BVar1 == BT_TOWER5)))) &&
         ((((DAT_TileMapState.LogicLayer[iVar2] & 0x10000000U) != 0 &&
           (DAT_TileMapState.UnitLayer[iVar2] == 0)) &&
          (DAT_BuildingsState.buildings[iVar9].containsSiegeMangonel1OrBallista2 == 0)))) {
        _HoldStrong::Rendering::ViewportRenderState::createFloatingLayerElement
                  (&DAT_ViewportRenderState,GID_BODY_MANGONEL,1,0,0,iVar2,5);
        return;
      }
      _HoldStrong::Rendering::ViewportRenderState::createFloatingLayerElement
                (&DAT_ViewportRenderState,GID_BODY_MANGONEL,1,0,0,iVar2,0x100005);
      return;
    }
    if (iVar9 == 0) {
      return;
    }
    if (DAT_BuildingsState.buildings[iVar9].owner != DAT_GameSynchronyState.currentPlayerSlotID) {
      return;
    }
    BVar1 = DAT_BuildingsState.buildings[iVar9].buildingType;
    if ((BVar1 != BT_TOWER4) && (BVar1 != BT_TOWER5)) {
      return;
    }
    if ((DAT_TileMapState.LogicLayer[iVar2] & 0x10000000U) == 0) {
      return;
    }
    if (DAT_TileMapState.UnitLayer[iVar2] != 0) {
      return;
    }
    if (DAT_BuildingsState.buildings[iVar9].containsSiegeMangonel1OrBallista2 != 0) {
      return;
    }
    iVar2 = Game::GameStateStructures::checkRequiredResourcesForBuildingOrPlanToBuy
                      (&DAT_GameState,M_MAPPER_MANGONEL,DAT_GameSynchronyState.currentPlayerSlotID,
                       TRUE);
    if (iVar2 == 0) {
      return;
    }
    HoveredState::createHoverStateElement
              (&DAT_HoveredState,DAT_TileMapState.DAT_ClickedTileX,DAT_TileMapState.DAT_ClickedTileY
               ,DAT_TileMapState.currentMapperCommand,DAT_TileMapState.DAT_BuildingSize,0);
    iVar2 = (int)(short)DAT_BuildingsState.buildings[iVar9].y;
    DAT_TileMapState.DAT_ClickedTileX = (short)DAT_BuildingsState.buildings[iVar9].x + 2;
    DAT_TileMapState.DAT_ClickedTileY = iVar2 + 2;
    DAT_GameSynchronyState.DAT_GameCommandParam0 = DAT_TileMapState.DAT_ClickedTileX * 8 + 4;
    DAT_GameSynchronyState.DAT_GameCommandParam1 = DAT_TileMapState.DAT_ClickedTileY * 8 + 4;
    DAT_GameSynchronyState.DAT_GameCommandParam2 =
         (GmID)*(byte *)(DAT_ViewportRenderState.translationMatrix[iVar2 + 2].addXgetTile +
                         0x1d32c38 + DAT_TileMapState.DAT_ClickedTileX);
    DAT_GameSynchronyState.DAT_GameCommandParam3 = 0x29;
    Synchrony::GameSynchronyState::queueCommand(&DAT_GameSynchronyState,GCT_SIEGE_TENT);
    return;
  }
  if (DAT_TileMapState.currentMapperCommand == M_MAPPER_BALLISTA) {
    iVar2 = DAT_ViewportRenderState.translationMatrix
            [DAT_ViewportRenderState.viewportState.mouseTileY].addXgetTile +
            DAT_ViewportRenderState.viewportState.mouseTileX;
    iVar9 = (int)(short)DAT_TileMapState.BuildingLayer[iVar2];
    if (DAT_MouseState.draggingStopped == FALSE) {
      if ((((iVar9 != 0) &&
           (DAT_BuildingsState.buildings[iVar9].owner == DAT_GameSynchronyState.currentPlayerSlotID)
           ) && ((BVar1 = DAT_BuildingsState.buildings[iVar9].buildingType, BVar1 == BT_TOWER4 ||
                 (BVar1 == BT_TOWER5)))) &&
         ((((DAT_TileMapState.LogicLayer[iVar2] & 0x10000000U) != 0 &&
           (DAT_TileMapState.UnitLayer[iVar2] == 0)) &&
          (DAT_BuildingsState.buildings[iVar9].containsSiegeMangonel1OrBallista2 == 0)))) {
        _HoldStrong::Rendering::ViewportRenderState::createFloatingLayerElement
                  (&DAT_ViewportRenderState,GID_BODY_BALLISTA,1,0,0,iVar2,5);
        return;
      }
      _HoldStrong::Rendering::ViewportRenderState::createFloatingLayerElement
                (&DAT_ViewportRenderState,GID_BODY_BALLISTA,1,0,0,iVar2,0x100005);
      return;
    }
    if (iVar9 == 0) {
      return;
    }
    if (DAT_BuildingsState.buildings[iVar9].owner != DAT_GameSynchronyState.currentPlayerSlotID) {
      return;
    }
    BVar1 = DAT_BuildingsState.buildings[iVar9].buildingType;
    if ((BVar1 != BT_TOWER4) && (BVar1 != BT_TOWER5)) {
      return;
    }
    if ((DAT_TileMapState.LogicLayer[iVar2] & 0x10000000U) == 0) {
      return;
    }
    if (DAT_TileMapState.UnitLayer[iVar2] != 0) {
      return;
    }
    if (DAT_BuildingsState.buildings[iVar9].containsSiegeMangonel1OrBallista2 != 0) {
      return;
    }
    iVar2 = Game::GameStateStructures::checkRequiredResourcesForBuildingOrPlanToBuy
                      (&DAT_GameState,M_MAPPER_BALLISTA,DAT_GameSynchronyState.currentPlayerSlotID,
                       TRUE);
    if (iVar2 == 0) {
      return;
    }
    HoveredState::createHoverStateElement
              (&DAT_HoveredState,DAT_TileMapState.DAT_ClickedTileX,DAT_TileMapState.DAT_ClickedTileY
               ,DAT_TileMapState.currentMapperCommand,DAT_TileMapState.DAT_BuildingSize,0);
    iVar2 = (int)(short)DAT_BuildingsState.buildings[iVar9].y;
    DAT_TileMapState.DAT_ClickedTileX = (short)DAT_BuildingsState.buildings[iVar9].x + 2;
    DAT_TileMapState.DAT_ClickedTileY = iVar2 + 2;
    DAT_GameSynchronyState.DAT_GameCommandParam0 = DAT_TileMapState.DAT_ClickedTileX * 8 + 4;
    DAT_GameSynchronyState.DAT_GameCommandParam1 = DAT_TileMapState.DAT_ClickedTileY * 8 + 4;
    DAT_GameSynchronyState.DAT_GameCommandParam2 =
         (GmID)*(byte *)(DAT_ViewportRenderState.translationMatrix[iVar2 + 2].addXgetTile +
                         0x1d32c38 + DAT_TileMapState.DAT_ClickedTileX);
    DAT_GameSynchronyState.DAT_GameCommandParam3 = 0x3d;
    Synchrony::GameSynchronyState::queueCommand(&DAT_GameSynchronyState,GCT_SIEGE_TENT);
    return;
  }
  if (((DAT_TileMapState.currentMapperCommand != M_MAPPER_FLAG_TYPE0) &&
      (DAT_TileMapState.currentMapperCommand != M_MAPPER_FLAG_TYPE1)) &&
     ((DAT_TileMapState.currentMapperCommand != M_MAPPER_FLAG_TYPE2 &&
      (DAT_TileMapState.currentMapperCommand != M_MAPPER_FLAG_TYPE3)))) {
    if (DAT_TileMapState.currentMapperCommand == M_MAPPER_HEADS) {
      iVar2 = DAT_ViewportRenderState.translationMatrix
              [DAT_ViewportRenderState.viewportState.mouseTileY].addXgetTile +
              DAT_ViewportRenderState.viewportState.mouseTileX;
      iVar9 = DAT_TileMapState.field193_0x554a1c + 1;
      if (DAT_MouseState.draggingStopped == FALSE) {
        iVar3 = Map::TileMapState::getTotalHeightAt
                          (&DAT_TileMapState,iVar2,DAT_GameSynchronyState.currentPlayerSlotID);
        if ((-1 < iVar3) && ((DAT_TileMapState.MiscDisplayLayer[iVar2] & 0x1000) == 0)) {
          _HoldStrong::Rendering::ViewportRenderState::createFloatingLayerElement
                    (&DAT_ViewportRenderState,GID_ANIM_HEADS,iVar9,0xf,7,iVar2,0x1d);
          return;
        }
        _HoldStrong::Rendering::ViewportRenderState::createFloatingLayerElement
                  (&DAT_ViewportRenderState,GID_ANIM_HEADS,iVar9,0xf,7,iVar2,0x18001d);
        return;
      }
      iVar9 = Map::TileMapState::getTotalHeightAt
                        (&DAT_TileMapState,iVar2,DAT_GameSynchronyState.currentPlayerSlotID);
      if (iVar9 < 0) {
        return;
      }
      if ((DAT_TileMapState.MiscDisplayLayer[iVar2] & 0x1000) != 0) {
        return;
      }
      iVar2 = DAT_TileMapState.DAT_ClickedTileY * 8;
      iVar3 = DAT_TileMapState.DAT_ClickedTileX * 8;
      HoveredState::createHoverStateElement
                (&DAT_HoveredState,DAT_TileMapState.DAT_ClickedTileX,
                 DAT_TileMapState.DAT_ClickedTileY,DAT_TileMapState.currentMapperCommand,
                 DAT_TileMapState.field193_0x554a1c,0);
      DAT_GameSynchronyState.DAT_GameCommandParam5 = DAT_TileMapState.field193_0x554a1c;
      DAT_GameSynchronyState.DAT_GameCommandParam0 = DAT_GameSynchronyState.currentPlayerSlotID;
      DAT_GameSynchronyState.DAT_GameCommandParam4 = 0xf;
      DAT_GameSynchronyState.DAT_GameCommandParam1 = iVar3;
      DAT_GameSynchronyState.DAT_GameCommandParam2 = iVar2;
      DAT_GameSynchronyState.DAT_GameCommandParam3 = iVar9;
      Synchrony::GameSynchronyState::queueCommand(&DAT_GameSynchronyState,GCT_SPAWN_ENTITY);
      DAT_TileMapState.field193_0x554a1c = (int)SEC_RNG.currentNumber1 % 7;
      Random::RNG::nextRandomNumber1(&SEC_RNG);
      return;
    }
    if (DAT_TileMapState.currentMapperCommand == M_MAPPER_BRAZIER) {
      iVar2 = DAT_ViewportRenderState.translationMatrix
              [DAT_ViewportRenderState.viewportState.mouseTileY].addXgetTile +
              DAT_ViewportRenderState.viewportState.mouseTileX;
      bVar11 = true;
      if ((DAT_GameCore.gameMode_2 == GM_SIEGE_THAT) &&
         (Map::Buildings::BuildingsState::getBuildingCost
                    (&DAT_BuildingsState,M_MAPPER_BRAZIER,&local_8,(int *)&local_4),
         DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].startResources
         [0xf] < (int)local_4)) {
        bVar11 = false;
      }
      if (DAT_MouseState.draggingStopped == FALSE) {
        uVar4 = Map::TileMapState::getHeightAtTileIncludingOwnersBuildings
                          (&DAT_TileMapState,iVar2,DAT_GameSynchronyState.currentPlayerSlotID);
        if ((uVar4 == 0) || (!bVar11)) {
          iVar9 = 0x10001d;
        }
        else {
          iVar9 = 0x1d;
        }
        _HoldStrong::Rendering::ViewportRenderState::createFloatingLayerElement
                  (&DAT_ViewportRenderState,GID_BODY_BRAZIER,1,0xf,7,iVar2,iVar9);
        return;
      }
      uVar4 = Map::TileMapState::getHeightAtTileIncludingOwnersBuildings
                        (&DAT_TileMapState,iVar2,DAT_GameSynchronyState.currentPlayerSlotID);
      if (uVar4 == 0) {
        return;
      }
      if (!bVar11) {
        return;
      }
      HoveredState::createHoverStateElement
                (&DAT_HoveredState,DAT_TileMapState.DAT_ClickedTileX,
                 DAT_TileMapState.DAT_ClickedTileY,DAT_TileMapState.currentMapperCommand,
                 DAT_TileMapState.DAT_BuildingSize,0);
      imageX = DAT_TileMapState.DAT_ClickedTileX * 8;
      imageY = DAT_TileMapState.DAT_ClickedTileY * 8;
      DAT_GameSynchronyState.DAT_GameCommandParam3 =
           Map::TileMapState::getTotalHeightAtTile(&DAT_TileMapState,iVar2);
      if (DAT_TileMapState.mapOrientation == 2) {
        imageX = imageX + GID_TILE_BUILDINGS_2;
      }
      else if (DAT_TileMapState.mapOrientation == 4) {
        imageX = imageX + GID_TILE_BUILDINGS_2;
        imageY = imageY + GID_TILE_BUILDINGS_2;
      }
      else if (DAT_TileMapState.mapOrientation == 6) {
        imageY = imageY + GID_TILE_BUILDINGS_2;
      }
      DAT_GameSynchronyState.DAT_GameCommandParam4 = GID_TILE_FARMLAND;
      goto LAB_004467a9;
    }
    if ((((((DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINT1) ||
           (DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINT2)) ||
          (DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINT3)) ||
         ((DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINT4 ||
          (DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINT5)))) ||
        (DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINT6)) ||
       (DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINT7)) {
      Map::Buildings::BuildingsState::createEntityForAssemblyPointsForActiveTabType
                (&DAT_BuildingsState);
      iVar9 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.DAT_ClickedTileY].
              addXgetTile + DAT_TileMapState.DAT_ClickedTileX;
      iVar2 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].barracks.id;
      if (iVar2 < 1) {
        bVar11 = false;
      }
      else {
        iVar3 = Map::Navigation::PathFindingState::calculateCanPlayerUnitsNavigateToAreaFromArea
                          (&DAT_PathFindingState,DAT_GameSynchronyState.currentPlayerSlotID,
                           (int)(short)DAT_TileMapState.PathConnectionLayer
                                       [(int)DAT_GameState.playerDataArray
                                             [DAT_GameSynchronyState.currentPlayerSlotID].
                                             barracksParadegroundLocations[0][0].x +
                                        DAT_ViewportRenderState.translationMatrix
                                        [DAT_GameState.playerDataArray
                                         [DAT_GameSynchronyState.currentPlayerSlotID].
                                         barracksParadegroundLocations[0][0].y].addXgetTile],
                           (int)(short)DAT_TileMapState.PathConnectionLayer[iVar9],0);
        bVar11 = iVar3 != 0;
        if ((short)DAT_TileMapState.BuildingLayer[iVar9] == iVar2) {
          bVar11 = true;
        }
      }
      if (DAT_MouseState.draggingStopped != FALSE) {
        if (!bVar11) {
          return;
        }
        DAT_GameSynchronyState.DAT_GameCommandParam0 =
             DAT_TileMapState.currentMapperCommand - M_MAPPER_PLACE_ASSEMBLY_POINT1;
LAB_004465a6:
        DAT_GameSynchronyState.DAT_GameCommandParam1 = DAT_TileMapState.DAT_ClickedTileX;
        DAT_GameSynchronyState.DAT_GameCommandParam2 = DAT_TileMapState.DAT_ClickedTileY;
        Synchrony::GameSynchronyState::queueCommand
                  (&DAT_GameSynchronyState,
                   GCT_SHARE_GAME_STATE_PARTIAL_HASHES|GCT_MULTIPLAYER_INITIATE_ANNOUNCE_HOST);
        DAT_TileMapState.currentMapperCommand = M_MAPPER_NULL;
        return;
      }
LAB_0044654b:
      if (bVar11) {
        iVar2 = 0xd;
        goto LAB_0044655d;
      }
LAB_00446558:
      iVar2 = 0x18000d;
LAB_0044655d:
      _HoldStrong::Rendering::ViewportRenderState::createFloatingLayerElement
                (&DAT_ViewportRenderState,GID_FLOATS_NEW,0x61,0xf,7,iVar9,iVar2);
      return;
    }
                    /* These mappers are likely wrong in SHC */
    if ((((DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINTM1) ||
         (DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINTM2)) ||
        ((DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINTM3 ||
         (((DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINTM4 ||
           (DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINTM5)) ||
          (DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINTM6)))))) ||
       (DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINTM7)) {
      Map::Buildings::BuildingsState::createEntityForAssemblyPointsForActiveTabType
                (&DAT_BuildingsState);
      iVar9 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.DAT_ClickedTileY].
              addXgetTile + DAT_TileMapState.DAT_ClickedTileX;
      iVar2 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
              mercenaryPost.id;
      if (iVar2 < 1) {
        bVar11 = false;
      }
      else {
        iVar3 = Map::Navigation::PathFindingState::calculateCanPlayerUnitsNavigateToAreaFromArea
                          (&DAT_PathFindingState,DAT_GameSynchronyState.currentPlayerSlotID,
                           (int)(short)DAT_TileMapState.PathConnectionLayer
                                       [(int)DAT_GameState.playerDataArray
                                             [DAT_GameSynchronyState.currentPlayerSlotID].structure.
                                             mercenaryOutpostCampgroundLocations[0].x +
                                        DAT_ViewportRenderState.translationMatrix
                                        [DAT_GameState.playerDataArray
                                         [DAT_GameSynchronyState.currentPlayerSlotID].structure.
                                         mercenaryOutpostCampgroundLocations[0].y].addXgetTile],
                           (int)(short)DAT_TileMapState.PathConnectionLayer[iVar9],0);
        bVar11 = iVar3 != 0;
        if ((short)DAT_TileMapState.BuildingLayer[iVar9] == iVar2) {
          bVar11 = true;
        }
      }
      if (DAT_MouseState.draggingStopped != FALSE) {
        if (!bVar11) {
          return;
        }
        DAT_GameSynchronyState.DAT_GameCommandParam0 =
             DAT_TileMapState.currentMapperCommand - M_MAPPER_PEOPLE_ARAB_BOW;
        goto LAB_004465a6;
      }
      goto LAB_0044654b;
    }
    if ((DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINTE1) ||
       (DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINTE2)) {
      Map::Buildings::BuildingsState::createEntityForAssemblyPointsForActiveTabType
                (&DAT_BuildingsState);
      iVar9 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.DAT_ClickedTileY].
              addXgetTile + DAT_TileMapState.DAT_ClickedTileX;
      iVar2 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
              engineersGuild.id;
      if (iVar2 < 1) {
        bVar11 = false;
      }
      else {
        iVar3 = Map::Navigation::PathFindingState::calculateCanPlayerUnitsNavigateToAreaFromArea
                          (&DAT_PathFindingState,DAT_GameSynchronyState.currentPlayerSlotID,
                           (int)(short)DAT_TileMapState.PathConnectionLayer
                                       [(int)DAT_GameState.playerDataArray
                                             [DAT_GameSynchronyState.currentPlayerSlotID].
                                             engineersParadegroundLocations[0].x +
                                        DAT_ViewportRenderState.translationMatrix
                                        [DAT_GameState.playerDataArray
                                         [DAT_GameSynchronyState.currentPlayerSlotID].
                                         engineersParadegroundLocations[0].y].addXgetTile],
                           (int)(short)DAT_TileMapState.PathConnectionLayer[iVar9],0);
        bVar11 = iVar3 != 0;
        if ((short)DAT_TileMapState.BuildingLayer[iVar9] == iVar2) {
          bVar11 = true;
        }
      }
      if (DAT_MouseState.draggingStopped != FALSE) {
        if (!bVar11) {
          return;
        }
        DAT_GameSynchronyState.DAT_GameCommandParam0 =
             DAT_TileMapState.currentMapperCommand - M_MAPPER_SUB_MENU_GOOD;
        goto LAB_004465a6;
      }
      goto LAB_0044654b;
    }
    if (DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINTT1) {
      Map::Buildings::BuildingsState::createEntityForAssemblyPointsForActiveTabType
                (&DAT_BuildingsState);
      iVar9 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.DAT_ClickedTileY].
              addXgetTile + DAT_TileMapState.DAT_ClickedTileX;
      iVar2 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
              tunnelersGuild.id;
      if (iVar2 < 1) {
        bVar11 = false;
      }
      else {
        iVar3 = Map::Navigation::PathFindingState::calculateCanPlayerUnitsNavigateToAreaFromArea
                          (&DAT_PathFindingState,DAT_GameSynchronyState.currentPlayerSlotID,
                           (int)(short)DAT_TileMapState.PathConnectionLayer
                                       [(int)DAT_GameState.playerDataArray
                                             [DAT_GameSynchronyState.currentPlayerSlotID].
                                             tunnelersGuildParadegroundLocations[0].x +
                                        DAT_ViewportRenderState.translationMatrix
                                        [DAT_GameState.playerDataArray
                                         [DAT_GameSynchronyState.currentPlayerSlotID].
                                         tunnelersGuildParadegroundLocations[0].y].addXgetTile],
                           (int)(short)DAT_TileMapState.PathConnectionLayer[iVar9],0);
        bVar11 = iVar3 != 0;
        if ((short)DAT_TileMapState.BuildingLayer[iVar9] == iVar2) {
          bVar11 = true;
        }
      }
      if (DAT_MouseState.draggingStopped != FALSE) {
        if (!bVar11) {
          return;
        }
        DAT_GameSynchronyState.DAT_GameCommandParam0 = 0x1e;
        goto LAB_004465a6;
      }
      goto LAB_0044654b;
    }
    if (DAT_TileMapState.currentMapperCommand == M_MAPPER_PLACE_ASSEMBLY_POINTK1) {
      Map::Buildings::BuildingsState::createEntityForAssemblyPointsForActiveTabType
                (&DAT_BuildingsState);
      iVar9 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.DAT_ClickedTileY].
              addXgetTile + DAT_TileMapState.DAT_ClickedTileX;
      iVar2 = Map::Navigation::PathFindingState::calculateCanPlayerUnitsNavigateToAreaFromArea
                        (&DAT_PathFindingState,DAT_GameSynchronyState.currentPlayerSlotID,
                         (int)(short)DAT_TileMapState.PathConnectionLayer
                                     [DAT_ViewportRenderState.translationMatrix
                                      [DAT_GameState.playerDataArray
                                       [DAT_GameSynchronyState.currentPlayerSlotID].campground.
                                       yEntry].addXgetTile +
                                      DAT_GameState.playerDataArray
                                      [DAT_GameSynchronyState.currentPlayerSlotID].campground.xEntry
                                     ],(int)(short)DAT_TileMapState.PathConnectionLayer[iVar9],0);
      bVar11 = DAT_BuildingsState.buildings[(short)DAT_TileMapState.BuildingLayer[iVar9]].
               buildingType == BT_CATHEDRAL;
      if (DAT_MouseState.draggingStopped != FALSE) {
        if (!bVar11 && iVar2 == 0) {
          return;
        }
        DAT_GameSynchronyState.DAT_GameCommandParam0 = 0x28;
        goto LAB_004465a6;
      }
      if (bVar11 || iVar2 != 0) {
        iVar2 = 0xd;
        goto LAB_0044655d;
      }
      goto LAB_00446558;
    }
    if (DAT_TileMapState.currentMapperCommand - M_MAPPER_PEOPLE_ARCHERS < 0x11) {
      Global::PlaceUnit();
      return;
    }
    if (DAT_TileMapState.currentMapperCommand - M_MAPPER_PEOPLE_ARAB_BOW < 8) {
      Global::PlaceUnit();
      return;
    }
    DAT_TileMapState.DAT_ClickedTileX =
         DAT_ViewportRenderState.viewportState.mouseTileX - DAT_TileMapState.DAT_BuildingSize / 2;
    DAT_TileMapState.DAT_ClickedTileY =
         DAT_ViewportRenderState.viewportState.mouseTileY - DAT_TileMapState.DAT_BuildingSize / 2;
    DAT_TileMapState.DAT_TempBuildingRotation = 0;
    MVar10 = DAT_TileMapState.currentMapperCommand;
    if (DAT_GameCore.currentMenuViewType == MVT_MAP_EDITOR_LANDSCAPING) {
      if (DAT_TileMapState.currentMapperCommand != M_MAPPER_KEEP1) {
        if (DAT_TileMapState.currentMapperCommand != M_MAPPER_KEEP2) {
          if (DAT_TileMapState.currentMapperCommand != M_MAPPER_KEEP3) goto LAB_00445c46;
          if (DAT_GameCore.field106_0x1540 != 0) {
            Map::TileMapState::checkBuildingCanBePlacedHere
                      (&DAT_TileMapState,DAT_GameSynchronyState.currentPlayerSlotID,
                       DAT_TileMapState.DAT_ClickedTileX,DAT_TileMapState.DAT_ClickedTileY,
                       M_MAPPER_KEEP3,DAT_TileMapState.DAT_BuildingSize);
          }
        }
        if (DAT_GameCore.field105_0x153c != 0) {
          Map::TileMapState::checkBuildingCanBePlacedHere
                    (&DAT_TileMapState,DAT_GameSynchronyState.currentPlayerSlotID,
                     DAT_TileMapState.DAT_ClickedTileX,DAT_TileMapState.DAT_ClickedTileY,
                     M_MAPPER_KEEP2,DAT_TileMapState.DAT_BuildingSize);
        }
      }
      if (DAT_GameCore.mapU2MiddleBytes != 0) {
        MVar10 = M_MAPPER_KEEP1;
        goto LAB_00445c46;
      }
    }
    else {
LAB_00445c46:
      Map::TileMapState::checkBuildingCanBePlacedHere
                (&DAT_TileMapState,DAT_GameSynchronyState.currentPlayerSlotID,
                 DAT_TileMapState.DAT_ClickedTileX,DAT_TileMapState.DAT_ClickedTileY,MVar10,
                 DAT_TileMapState.DAT_BuildingSize);
    }
    switch(DAT_TileMapState.currentMapperCommand) {
    case M_MAPPER_FLETCHER:
    case M_MAPPER_BAKER:
    case M_MAPPER_BREWER:
    case M_MAPPER_POLETURNER:
    case M_MAPPER_BLACKSMITH:
    case M_MAPPER_ARMOURER:
    case M_MAPPER_TANNER:
      Map::TileMapState::determineBuildingPlacementRotation
                (DAT_TileMapState.DAT_ClickedTileX,DAT_TileMapState.DAT_ClickedTileY);
      break;
    case M_MAPPER_DRAWBRIDGE:
      Map::TileMapState::checkDrawbridgePlacement
                (&DAT_TileMapState,DAT_TileMapState.DAT_ClickedTileX,
                 DAT_TileMapState.DAT_ClickedTileY);
    }
    uVar8 = DAT_ViewportRenderState.viewportState.mouseTileY;
    uVar4 = DAT_ViewportRenderState.viewportState.mouseTileX;
    MVar10 = DAT_TileMapState.currentMapperCommand;
    if (((DAT_TileMapState.currentMapperCommand == M_MAPPER_MOAT) ||
        (DAT_TileMapState.currentMapperCommand == M_MAPPER_ANTIMOAT)) ||
       ((DAT_TileMapState.currentMapperCommand == M_MAPPER_DUGMOAT ||
        (DAT_TileMapState.currentMapperCommand == M_MAPPER_UNDUGMOAT)))) {
      DAT_TileMapState.editorActiveBrush = 2;
      BVar6 = _HoldStrong::Rendering::ViewportRenderState::xyAreValid
                        (&DAT_ViewportRenderState,DAT_ViewportRenderState.viewportState.mouseTileX,
                         DAT_ViewportRenderState.viewportState.mouseTileY);
      if (BVar6 == FALSE) {
        return;
      }
      iVar2 = DAT_ViewportRenderState.translationMatrix[uVar8].addXgetTile + uVar4;
      if (((MVar10 == M_MAPPER_MOAT) || (MVar10 == M_MAPPER_DUGMOAT)) &&
         (iVar9 = Map::TileMapState::getUnownedMoatCount(&DAT_TileMapState),
         uVar4 = DAT_ViewportRenderState.viewportState.mouseTileX,
         MVar10 = DAT_TileMapState.currentMapperCommand,
         uVar8 = DAT_ViewportRenderState.viewportState.mouseTileY, iVar9 < 0xf)) {
        DAT_TileMapState.buildingPlacementFail = TRUE;
        Map::TileMapState::renderPreviewMapperWithBrush
                  (&DAT_TileMapState,DAT_ViewportRenderState.viewportState.mouseTileX,
                   DAT_ViewportRenderState.viewportState.mouseTileY,
                   DAT_TileMapState.currentMapperCommand);
        BottomLeftTextDisplayState::setBottomLeftTextDisplayText
                  (&DAT_BottomLeftTextDisplayState,1,8,0x14d,(TextMessageBLLookupStructUnion)0x0,100
                   ,6000);
        return;
      }
      if (((DAT_MouseState.leftClickState == FALSE) || (iVar2 == DAT_00b96110)) &&
         (iVar2 = DAT_00b96110, DAT_MouseState.draggingStopped == FALSE)) {
        Map::TileMapState::renderPreviewMapperWithBrush(&DAT_TileMapState,uVar4,uVar8,MVar10);
        return;
      }
      DAT_00b96110 = iVar2;
      BVar6 = Map::Navigation::PathFindingState::isSignPostWithinDistance
                        (&DAT_PathFindingState,uVar4,uVar8,
                         DAT_GameState.mapAndTime.unk_signpostDistance + 5);
      if (BVar6 != FALSE) {
        BottomLeftTextDisplayState::setBottomLeftTextDisplayText
                  (&DAT_BottomLeftTextDisplayState,1,0x4d,0x15,(TextMessageBLLookupStructUnion)0x0,
                   100,6000);
        return;
      }
      if (((DAT_TileMapState.currentMapperCommand == M_MAPPER_MOAT) ||
          (DAT_TileMapState.currentMapperCommand == M_MAPPER_ANTIMOAT)) &&
         (BVar6 = Map::TileMapState::isValidCastleSiteLocation
                            (&DAT_TileMapState,DAT_ViewportRenderState.viewportState.mouseTileX,
                             DAT_ViewportRenderState.viewportState.mouseTileY,
                             DAT_TileMapState.currentMapperCommand), BVar6 == FALSE)) {
        return;
      }
      DVar5 = DAT_00b98450;
      if ((DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) &&
         (DAT_GameSynchronyState.currentGameMode != GM_SKIRMISH_SINGLE_PLAYER)) {
        DVar5 = timeGetTime();
        if (DAT_00b98450 == 0) {
          DVar5 = timeGetTime();
        }
        else if (DVar5 - DAT_00b98450 < 0xc9) {
          return;
        }
      }
      DAT_00b98450 = DVar5;
      DAT_GameSynchronyState.DAT_GameCommandParam0 =
           DAT_ViewportRenderState.viewportState.mouseTileX;
      DAT_GameSynchronyState.DAT_GameCommandParam1 =
           DAT_ViewportRenderState.viewportState.mouseTileY;
      DAT_GameSynchronyState.DAT_GameCommandParam2 = 2;
      DAT_GameSynchronyState.DAT_GameCommandParam3 = 0x40000000;
      if (DAT_TileMapState.currentMapperCommand != M_MAPPER_MOAT) {
        if (DAT_TileMapState.currentMapperCommand == M_MAPPER_ANTIMOAT) {
          DAT_GameSynchronyState.DAT_GameCommandParam4 = 1;
          Synchrony::GameSynchronyState::queueCommand(&DAT_GameSynchronyState,GCT_SET_TERRAIN);
          return;
        }
        DAT_GameSynchronyState.DAT_GameCommandParam4 =
             (DAT_TileMapState.currentMapperCommand != M_MAPPER_DUGMOAT) + 2;
        Synchrony::GameSynchronyState::queueCommand(&DAT_GameSynchronyState,GCT_SET_TERRAIN);
        return;
      }
      DAT_GameSynchronyState.DAT_GameCommandParam4 = 0;
      Synchrony::GameSynchronyState::queueCommand(&DAT_GameSynchronyState,GCT_SET_TERRAIN);
      return;
    }
    if (DAT_TileMapState.currentMapperCommand == M_MAPPER_PITCH_DITCH) {
      iVar2 = Map::TileMapState::countUnownedPitchDitches(&DAT_TileMapState);
      if (iVar2 < 0xf) {
LAB_00445d3d:
        DAT_TileMapState.buildingPlacementFail = TRUE;
        BottomLeftTextDisplayState::setBottomLeftTextDisplayText
                  (&DAT_BottomLeftTextDisplayState,1,8,0x14d,(TextMessageBLLookupStructUnion)0x0,100
                   ,6000);
      }
    }
    else if ((DAT_BuildingsState.unknownCountdown01 < 3) ||
            (((DAT_BuildingsState.unknownCountdown01 < 0xb ||
              (((((DAT_TileMapState.currentMapperCommand != M_MAPPER_CATAPULT &&
                  (DAT_TileMapState.currentMapperCommand != M_MAPPER_TREBUCHET)) &&
                 (DAT_TileMapState.currentMapperCommand != M_MAPPER_SIEGE_TOWER)) &&
                ((DAT_TileMapState.currentMapperCommand != M_MAPPER_BATTERING_RAM &&
                 (DAT_TileMapState.currentMapperCommand != M_MAPPER_PORTABLE_SHIELD)))) &&
               (DAT_TileMapState.currentMapperCommand != M_MAPPER_ARAB_BALLISTA)))) &&
             ((DAT_TileMapState.currentMapperCommand != M_MAPPER_TUNNEL_CONSTRUCTION &&
              (DAT_BuildingsState.unknownCountdown01 < 0x14)))))) goto LAB_00445d3d;
    if (DAT_MouseState.leftClickStart != 0) {
      DAT_00b96110 = 0;
    }
    if (((DAT_MouseState.leftClickState != FALSE) &&
        (DAT_TileMapState.buildingPlacementFail == FALSE)) &&
       (DAT_TileMapState.currentMapperCommand == M_MAPPER_PITCH_DITCH)) {
      DVar5 = DAT_00b98454;
      if ((DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) &&
         (DAT_GameSynchronyState.currentGameMode != GM_SKIRMISH_SINGLE_PLAYER)) {
        DVar5 = timeGetTime();
        if (DAT_00b98454 == 0) {
          DVar5 = timeGetTime();
        }
        else if (DVar5 - DAT_00b98454 < 0xc9) {
          return;
        }
      }
      DAT_00b98454 = DVar5;
      iVar2 = DAT_ViewportRenderState.translationMatrix[DAT_TileMapState.DAT_ClickedTileY].
              addXgetTile + DAT_TileMapState.DAT_ClickedTileX;
      if (DAT_00b96110 == iVar2) goto LAB_00445e6f;
      if (DAT_00b96110 == 0) {
        Map::WallAndPitchState::resetWallAndPitchState(&DAT_WallAndPitchState);
      }
LAB_00445e0c:
      DAT_00b96110 = iVar2;
      iVar2 = Game::GameStateStructures::checkRequiredResourcesForBuildingOrPlanToBuy
                        (&DAT_GameState,DAT_TileMapState.currentMapperCommand,
                         DAT_GameSynchronyState.currentPlayerSlotID,TRUE);
      if (iVar2 == 0) {
        return;
      }
      DAT_GameSynchronyState.DAT_GameCommandParam0 = DAT_TileMapState.DAT_ClickedTileX;
      DAT_GameSynchronyState.DAT_GameCommandParam1 = DAT_TileMapState.DAT_ClickedTileY;
      DAT_GameSynchronyState.DAT_GameCommandParam2 = DAT_TileMapState.currentMapperCommand;
      DAT_GameSynchronyState.DAT_GameCommandParam3 = DAT_TileMapState.DAT_BuildingSize;
      DAT_GameSynchronyState.DAT_GameCommandParam4 = DAT_TileMapState.field78_0x55488c;
      if ((DAT_TileMapState.currentMapperCommand != M_MAPPER_GATE_MAIN) &&
         (DAT_TileMapState.currentMapperCommand != M_MAPPER_GATE_INNER)) {
        if (DAT_TileMapState.currentMapperCommand == M_MAPPER_GATE_WOOD1A) {
          DAT_GameSynchronyState.DAT_GameCommandParam4 = 0;
        }
        else if (DAT_TileMapState.currentMapperCommand == M_MAPPER_GATE_WOOD1B) {
          DAT_GameSynchronyState.DAT_GameCommandParam4 = 2;
        }
        else if (DAT_TileMapState.currentMapperCommand == M_MAPPER_GATE_WOOD1C) {
          DAT_GameSynchronyState.DAT_GameCommandParam4 = 4;
        }
        else if (DAT_TileMapState.currentMapperCommand == M_MAPPER_GATE_WOOD1D) {
          DAT_GameSynchronyState.DAT_GameCommandParam4 = 6;
        }
        else if (DAT_TileMapState.currentMapperCommand == M_MAPPER_GATE_STONE1B) {
          DAT_GameSynchronyState.DAT_GameCommandParam4 = 0x50;
        }
        else if (DAT_TileMapState.currentMapperCommand == M_MAPPER_GATE_STONE1A) {
          DAT_GameSynchronyState.DAT_GameCommandParam4 = 0x51;
        }
        else if (DAT_TileMapState.currentMapperCommand == M_MAPPER_GATE_STONE2B) {
          DAT_GameSynchronyState.DAT_GameCommandParam4 = 0x50;
        }
        else {
          DAT_GameSynchronyState.DAT_GameCommandParam4 = 0x51;
          if (DAT_TileMapState.currentMapperCommand != M_MAPPER_GATE_STONE2A) {
            DAT_GameSynchronyState.DAT_GameCommandParam4 = DAT_TileMapState.uiBuildingRotation;
          }
        }
      }
      HoveredState::createHoverStateElement
                (&DAT_HoveredState,DAT_TileMapState.DAT_ClickedTileX,
                 DAT_TileMapState.DAT_ClickedTileY,DAT_TileMapState.currentMapperCommand,
                 DAT_TileMapState.DAT_BuildingSize,DAT_GameSynchronyState.DAT_GameCommandParam4);
      DAT_GameSynchronyState.DAT_GameCommandParam5 = DAT_TribesState.DAT_CurrentTribeID;
                    /* called when placing a woodcutter */
      Synchrony::GameSynchronyState::queueCommand(&DAT_GameSynchronyState,GCT_PLACE_BUILDING);
      if (0x144 < (int)DAT_TileMapState.currentMapperCommand) {
        switch(DAT_TileMapState.currentMapperCommand) {
        case M_MAPPER_POND1:
        case M_MAPPER_POND2_SMALL:
        case M_MAPPER_POND3_LARGE1:
        case M_MAPPER_POND4_LARGE2:
        case M_MAPPER_WELL:
          goto switchD_00446116_caseD_145;
        default:
          return;
        case M_MAPPER_ARAB_BALLISTA:
          goto switchD_00446116_caseD_166;
        }
      }
      if (DAT_TileMapState.currentMapperCommand != M_MAPPER_DANCING_BEAR) {
        if (0xc2 < (int)DAT_TileMapState.currentMapperCommand) {
          switch(DAT_TileMapState.currentMapperCommand) {
          case M_MAPPER_CESS_PIT1:
          case M_MAPPER_CESS_PIT2:
          case M_MAPPER_CESS_PIT3:
          case M_MAPPER_CESS_PIT4:
          case M_MAPPER_BURNING_STAKE:
          case M_MAPPER_GIBBET:
          case M_MAPPER_DUNGEON:
          case M_MAPPER_RACK_STRETCHING:
          case M_MAPPER_CHOPPING_BLOCK:
          case M_MAPPER_DUNKING_STOOL:
switchD_004460d6_caseD_12d:
            Helpers::SetTaxesSetting_unknown(3);
            return;
          default:
            return;
          case M_MAPPER_STATUE1:
          case M_MAPPER_STATUE2:
          case M_MAPPER_STATUE3:
          case M_MAPPER_STATUE4:
          case M_MAPPER_STATUE5:
          case M_MAPPER_SHRINE1:
          case M_MAPPER_SHRINE2:
          case M_MAPPER_SHRINE3:
          case M_MAPPER_SHRINE4:
          case M_MAPPER_SHRINE5:
            goto switchD_00446116_caseD_145;
          }
        }
        if ((int)DAT_TileMapState.currentMapperCommand < 0xbe) {
          switch(DAT_TileMapState.currentMapperCommand) {
          case M_MAPPER_TUNNEL_CONSTRUCTION:
            goto switchD_004460ba_caseD_42;
          default:
            return;
          case M_MAPPER_GARDEN1:
          case M_MAPPER_GARDEN2:
          case M_MAPPER_GARDEN3:
          case M_MAPPER_GARDEN4:
          case M_MAPPER_GARDEN5:
          case M_MAPPER_GARDEN6:
          case M_MAPPER_GARDEN7:
          case M_MAPPER_GARDEN8:
          case M_MAPPER_GARDEN9:
          case M_MAPPER_GARDEN10:
          case M_MAPPER_GARDEN11:
          case M_MAPPER_GARDEN12:
          case M_MAPPER_MAYPOLE:
            goto switchD_00446116_caseD_145;
          case M_MAPPER_GALLOWS:
          case M_MAPPER_STOCKS:
            goto switchD_004460d6_caseD_12d;
          }
        }
switchD_00446116_caseD_166:
        Audio::SFX::SFXState::playUnitSpeechEffect(&DAT_SFXState,0x15);
switchD_004460ba_caseD_42:
        DAT_TileMapState.currentMapperCommand = M_MAPPER_NULL;
        return;
      }
switchD_00446116_caseD_145:
      Helpers::SetTaxesSetting_unknown(2);
      return;
    }
LAB_00445e6f:
    if (DAT_MouseState.draggingStopped != FALSE) {
      iVar2 = DAT_00b96110;
      if (DAT_TileMapState.buildingPlacementFail != FALSE) {
        if (DAT_TileMapState.buildingPlacementFailReason == 1000) {
                    /* added by script: "Too many dog cages" */
          BottomLeftTextDisplayState::setBottomLeftTextDisplayText
                    (&DAT_BottomLeftTextDisplayState,1,0x101,2,(TextMessageBLLookupStructUnion)0x0,
                     100,6000);
          return;
        }
        if (DAT_TileMapState.buildingPlacementFailReason != BFRE_DEFAULT_CANT_PLACE_THAT_THERE) {
          BottomLeftTextDisplayState::setBottomLeftTextDisplayText
                    (&DAT_BottomLeftTextDisplayState,1,0x4d,
                     DAT_TileMapState.buildingPlacementFailReason,
                     (TextMessageBLLookupStructUnion)0x0,100,6000);
          Global::PlayPlacementWarning(DAT_TileMapState.buildingPlacementFailReason);
          return;
        }
        if (DAT_TileMapState.placementWarning != 0) {
          Global::PlayPlacementWarning
                    (BFRE_DEFAULT_CANT_PLACE_THAT_THERE1 - DAT_TileMapState.placementWarning);
          return;
        }
        if ((DAT_TileMapState.currentMapperCommand == M_MAPPER_PITCH_DITCH) && (DAT_00b96110 != 0))
        {
          return;
        }
        Global::PlayPlacementWarning(BFRE_DEFAULT_CANT_PLACE_THAT_THERE1);
        return;
      }
      goto LAB_00445e0c;
    }
    if (((int)DAT_TileMapState.currentMapperCommand < 0xbe) ||
       (((0xc2 < (int)DAT_TileMapState.currentMapperCommand &&
         (DAT_TileMapState.currentMapperCommand != M_MAPPER_ARAB_BALLISTA)) ||
        (DAT_TileMapState.buildingPlacementFail != FALSE)))) {
                    /* special check for some types? */
      Map::TileMapState::setConstructionGFXLayerBasedOnPlacementChecks
                (&DAT_TileMapState,DAT_TileMapState.DAT_ClickedTileX,
                 DAT_TileMapState.DAT_ClickedTileY,DAT_TileMapState.currentMapperCommand,
                 DAT_TileMapState.DAT_BuildingSize);
      return;
    }
                    /* Do for the 5 siege engines */
    iVar9 = 0;
    iVar2 = 0;
    uVar4 = DAT_TileMapState.DAT_ClickedTileY;
    uVar8 = DAT_TileMapState.DAT_ClickedTileX;
    switch(DAT_TileMapState.mapOrientation) {
    case 0:
      iVar9 = 0xd;
      uVar8 = DAT_TileMapState.DAT_ClickedTileX + 1;
      uVar4 = DAT_TileMapState.DAT_ClickedTileY + 1;
      iVar2 = 2;
      break;
    case 2:
      iVar9 = 0x2d;
      uVar8 = DAT_TileMapState.DAT_ClickedTileX - 1;
      uVar4 = DAT_TileMapState.DAT_ClickedTileY + 1;
      iVar2 = -0xe;
      break;
    case 4:
      iVar9 = 0xd;
      uVar8 = DAT_TileMapState.DAT_ClickedTileX - 1;
      iVar2 = -0x1e;
      goto LAB_00445eed;
    case 6:
      iVar9 = -0x13;
      uVar8 = DAT_TileMapState.DAT_ClickedTileX + 1;
      iVar2 = -0xc;
LAB_00445eed:
      uVar4 = DAT_TileMapState.DAT_ClickedTileY - 1;
    }
    _HoldStrong::Rendering::ViewportRenderState::createFloatingLayerElement
              (&DAT_ViewportRenderState,GID_BODY_TENT,1,iVar9,iVar2,
               DAT_ViewportRenderState.translationMatrix[uVar4].addXgetTile + uVar8,5);
    return;
  }
  iVar2 = DAT_ViewportRenderState.translationMatrix
          [DAT_ViewportRenderState.viewportState.mouseTileY].addXgetTile +
          DAT_ViewportRenderState.viewportState.mouseTileX;
  imageY = local_4;
  imageX = local_4;
  switch(DAT_TileMapState.currentMapperCommand) {
  case M_MAPPER_FLAG_TYPE0:
    local_8 = 9;
    imageY = GID_TILE_BUILDINGS_2;
    imageX = GID_TILE_GOODS;
    break;
  case M_MAPPER_FLAG_TYPE1:
    local_8 = 0x29;
    imageY = ~GID_TILE_NULL_1;
    imageX = GID_TILE_GOODS;
    break;
  case M_MAPPER_FLAG_TYPE2:
    local_8 = 0x49;
    imageY = GID_TILE_BUILDINGS_1;
    imageX = GID_TILE_BUILDINGS_1;
    break;
  case M_MAPPER_FLAG_TYPE3:
    local_8 = 1;
    imageY = GID_TILE_BUILDINGS_2;
    imageX = GID_TILE_BUILDINGS_1;
  }
  if (DAT_MouseState.draggingStopped == FALSE) {
    local_4 = GID_ANIM_FLAGS;
    if (DAT_TileMapState.currentMapperCommand == M_MAPPER_FLAG_TYPE3) {
      local_4 = GID_ANIM_CRUSADER_FLAG;
    }
    iVar9 = Map::TileMapState::getTotalHeightAt
                      (&DAT_TileMapState,iVar2,DAT_GameSynchronyState.currentPlayerSlotID);
    if ((-1 < iVar9) && ((DAT_TileMapState.MiscDisplayLayer[iVar2] & 0x1000) == 0)) {
      _HoldStrong::Rendering::ViewportRenderState::createFloatingLayerElement
                (&DAT_ViewportRenderState,local_4,local_8,imageX,imageY,iVar2,0xd);
      return;
    }
    _HoldStrong::Rendering::ViewportRenderState::createFloatingLayerElement
              (&DAT_ViewportRenderState,local_4,local_8,imageX,imageY,iVar2,0x18000d);
    return;
  }
  GVar7 = Map::TileMapState::getTotalHeightAt
                    (&DAT_TileMapState,iVar2,DAT_GameSynchronyState.currentPlayerSlotID);
  if ((int)GVar7 < 0) {
    return;
  }
  if ((DAT_TileMapState.MiscDisplayLayer[iVar2] & 0x1000) != 0) {
    return;
  }
  local_4 = GVar7;
  switch(DAT_TileMapState.currentMapperCommand) {
  case M_MAPPER_FLAG_TYPE0:
    GVar7 = GID_TILE_WALLS;
    break;
  case M_MAPPER_FLAG_TYPE1:
    imageY = DAT_TileMapState.DAT_ClickedTileY * 8;
    imageX = DAT_TileMapState.DAT_ClickedTileX * 8;
    Audio::SFX::SFXState::playSFXAtLocation
              (&DAT_SFXState,DAT_TileMapState.DAT_ClickedTileX,DAT_TileMapState.DAT_ClickedTileY,
               FX_LARGE_FLAG);
    GVar7 = GID_TILE_NULL_11;
    goto switchD_004466e9_caseD_4;
  case M_MAPPER_FLAG_TYPE2:
    GVar7 = GID_TILE_LAND_3;
    break;
  case M_MAPPER_FLAG_TYPE3:
    GVar7 = GID_TILE_NULL_13;
    break;
  default:
    goto switchD_004466e9_caseD_4;
  }
  imageY = DAT_TileMapState.DAT_ClickedTileY * 8;
  imageX = DAT_TileMapState.DAT_ClickedTileX * 8;
  Audio::SFX::SFXState::playSFXAtLocation
            (&DAT_SFXState,DAT_TileMapState.DAT_ClickedTileX,DAT_TileMapState.DAT_ClickedTileY,
             FX_SMALL_FLAG);
switchD_004466e9_caseD_4:
  HoveredState::createHoverStateElement
            (&DAT_HoveredState,DAT_TileMapState.DAT_ClickedTileX,DAT_TileMapState.DAT_ClickedTileY,
             DAT_TileMapState.currentMapperCommand,DAT_TileMapState.DAT_BuildingSize,0);
  DAT_GameSynchronyState.DAT_GameCommandParam3 = local_4;
  DAT_GameSynchronyState.DAT_GameCommandParam5 = DAT_GameSynchronyState.currentPlayerSlotID;
  DAT_GameSynchronyState.DAT_GameCommandParam4 = GVar7;
LAB_004467a9:
  DAT_GameSynchronyState.DAT_GameCommandParam0 = DAT_GameSynchronyState.currentPlayerSlotID;
  DAT_GameSynchronyState.DAT_GameCommandParam1 = imageX;
  DAT_GameSynchronyState.DAT_GameCommandParam2 = imageY;
  Synchrony::GameSynchronyState::queueCommand(&DAT_GameSynchronyState,GCT_SPAWN_ENTITY);
  return;
}


// ================= _HoldStrong::Commands::CommandSpawnEntity @ 004845b0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Commands::CommandSpawnEntity(void)

{
  uint entityID;
  int local_8;
  int local_4;
  
  DAT_GameSynchronyState.DAT_CommandSize = 9;
  if (DAT_GameSynchronyState.DAT_CommandActionPlan != GCS_SCHEDULE_AND_SEND) {
    if (DAT_GameSynchronyState.DAT_CommandActionPlan == GCS_EXECUTE) {
      Synchrony::GameSynchronyState::serializeOrDeserializeCommandParameter
                (&DAT_GameSynchronyState,&local_8,1,GCPL_DYNAMIC_COMMAND_DATA_ADDRESS,
                 GCPRW_DESERIALIZE_FROM_PARAM1);
      DAT_GameSynchronyState.DAT_GameCommandParam0 = (int)(char)local_8;
      Synchrony::GameSynchronyState::serializeOrDeserializeCommandParameter
                (&DAT_GameSynchronyState,&local_8,2,GCPL_DYNAMIC_COMMAND_DATA_ADDRESS,
                 GCPRW_DESERIALIZE_FROM_PARAM1);
      DAT_GameSynchronyState.DAT_GameCommandParam1 = (int)(short)local_8;
      Synchrony::GameSynchronyState::serializeOrDeserializeCommandParameter
                (&DAT_GameSynchronyState,&local_8,2,GCPL_DYNAMIC_COMMAND_DATA_ADDRESS,
                 GCPRW_DESERIALIZE_FROM_PARAM1);
      DAT_GameSynchronyState.DAT_GameCommandParam2 = (int)(short)local_8;
      Synchrony::GameSynchronyState::serializeOrDeserializeCommandParameter
                (&DAT_GameSynchronyState,&local_8,2,GCPL_DYNAMIC_COMMAND_DATA_ADDRESS,
                 GCPRW_DESERIALIZE_FROM_PARAM1);
      DAT_GameSynchronyState.DAT_GameCommandParam3 = (int)(short)local_8;
      Synchrony::GameSynchronyState::serializeOrDeserializeCommandParameter
                (&DAT_GameSynchronyState,&local_8,1,GCPL_DYNAMIC_COMMAND_DATA_ADDRESS,
                 GCPRW_DESERIALIZE_FROM_PARAM1);
      DAT_GameSynchronyState.DAT_GameCommandParam4 = (EntityType)(char)local_8;
      Synchrony::GameSynchronyState::serializeOrDeserializeCommandParameter
                (&DAT_GameSynchronyState,&local_8,1,GCPL_DYNAMIC_COMMAND_DATA_ADDRESS,
                 GCPRW_DESERIALIZE_FROM_PARAM1);
      DAT_GameSynchronyState.DAT_GameCommandParam5 = (uint)(char)local_8;
      entityID = Map::Entities::EntityState::spawnProjectileEntity
                           (&DAT_EntityState,0,DAT_GameSynchronyState.DAT_GameCommandParam0,
                            DAT_GameSynchronyState.DAT_GameCommandParam5,
                            DAT_GameSynchronyState.DAT_GameCommandParam1,
                            DAT_GameSynchronyState.DAT_GameCommandParam2,
                            DAT_GameSynchronyState.DAT_GameCommandParam3,
                            DAT_GameSynchronyState.DAT_GameCommandParam1,
                            DAT_GameSynchronyState.DAT_GameCommandParam2,
                            DAT_GameSynchronyState.DAT_GameCommandParam3,
                            DAT_GameSynchronyState.DAT_GameCommandParam4,0);
      if ((DAT_GameCore.gameMode_2 == GM_SIEGE_THAT) &&
         (DAT_GameSynchronyState.DAT_GameCommandParam4 == ET_BRAZIER)) {
        Map::Buildings::BuildingsState::getBuildingCost
                  (&DAT_BuildingsState,M_MAPPER_BRAZIER,&local_4,&local_8);
        Map::Buildings::BuildingsState::processResourceLoss
                  (&DAT_BuildingsState,DAT_GameSynchronyState.DAT_GameCommandParam0,RT_GOLD,local_8,
                   0);
      }
      if (DAT_GameSynchronyState.protocolInvokerPlayerID ==
          DAT_GameSynchronyState.currentPlayerSlotID) {
        Map::WallAndPitchState::startEntityDestructionConfirmation(&DAT_WallAndPitchState,entityID);
      }
    }
    return;
  }
  Synchrony::GameSynchronyState::serializeOrDeserializeCommandParameter
            (&DAT_GameSynchronyState,&DAT_GameSynchronyState.DAT_GameCommandParam0,1,
             GCPL_DYNAMIC_COMMAND_DATA_ADDRESS,GCPRW_SERIALIZE_INTO_PARAM_1);
  Synchrony::GameSynchronyState::serializeOrDeserializeCommandParameter
            (&DAT_GameSynchronyState,&DAT_GameSynchronyState.DAT_GameCommandParam1,2,
             GCPL_DYNAMIC_COMMAND_DATA_ADDRESS,GCPRW_SERIALIZE_INTO_PARAM_1);
  Synchrony::GameSynchronyState::serializeOrDeserializeCommandParameter
            (&DAT_GameSynchronyState,&DAT_GameSynchronyState.DAT_GameCommandParam2,2,
             GCPL_DYNAMIC_COMMAND_DATA_ADDRESS,GCPRW_SERIALIZE_INTO_PARAM_1);
  Synchrony::GameSynchronyState::serializeOrDeserializeCommandParameter
            (&DAT_GameSynchronyState,&DAT_GameSynchronyState.DAT_GameCommandParam3,2,
             GCPL_DYNAMIC_COMMAND_DATA_ADDRESS,GCPRW_SERIALIZE_INTO_PARAM_1);
  Synchrony::GameSynchronyState::serializeOrDeserializeCommandParameter
            (&DAT_GameSynchronyState,&DAT_GameSynchronyState.DAT_GameCommandParam4,1,
             GCPL_DYNAMIC_COMMAND_DATA_ADDRESS,GCPRW_SERIALIZE_INTO_PARAM_1);
  Synchrony::GameSynchronyState::serializeOrDeserializeCommandParameter
            (&DAT_GameSynchronyState,&DAT_GameSynchronyState.DAT_GameCommandParam5,1,
             GCPL_DYNAMIC_COMMAND_DATA_ADDRESS,GCPRW_SERIALIZE_INTO_PARAM_1);
  return;
}


// ================= _HoldStrong::Map::Navigation::PathFindingState::spreadAlgorithmForFlagsAndBraziersUnk @ 004a2a90 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

undefined4 __thiscall
_HoldStrong::Map::Navigation::PathFindingState::spreadAlgorithmForFlagsAndBraziersUnk
          (PathFindingState *this,int playerID,uint x,uint y,int param_4,int param_5)

{
  int *piVar1;
  short sVar2;
  int tile;
  uint uVar3;
  int iVar4;
  int iVar5;
  short *psVar6;
  int (*paiVar7) [8];
  int iVar8;
  int local_8;
  int local_4;
  
  uVar3 = y;
  if (((399 < x) || (399 < y)) || (*(char *)(y * 400 + 0x21aec98 + x) == '\0')) {
    return 0;
  }
  DAT_PathFindingState.calculations = DAT_PathFindingState.calculations + 1;
  DAT_PathFindingState.searchGeneration = DAT_PathFindingState.searchGeneration + 1;
  if (32000 < DAT_PathFindingState.searchGeneration) {
    DAT_PathFindingState.searchGeneration = 1;
    IO::LowLevelMemory::fillMemory_ByteValue
              (&DAT_LowLevelMemory,0x27420,'\0',DAT_TileMapState.WalkLayer);
  }
  DAT_PathFindingState.searchQueue.readIndex = 0;
  DAT_PathFindingState.searchQueue.writeIndex = 1;
  DAT_PathFindingState.searchQueue.currentDistance = 1;
  DAT_PathFindingState.searchQueue.yQueue[0] = (short)uVar3;
  DAT_PathFindingState.searchQueue.xQueue[0] = (short)x;
  DAT_PathFindingState.searchQueue.tilesQueue[0] =
       DAT_ViewportRenderState.translationMatrix[uVar3].addXgetTile + x;
  DAT_TileMapState.CertainPathLayer[DAT_PathFindingState.searchQueue.tilesQueue[0]] = 1;
  DAT_TileMapState.WalkLayer[DAT_PathFindingState.searchQueue.tilesQueue[0]] =
       (short)DAT_PathFindingState.searchGeneration;
  if (DAT_PathFindingState.searchQueue.readIndex != DAT_PathFindingState.searchQueue.writeIndex) {
    while ((tile = DAT_PathFindingState.searchQueue.tilesQueue
                   [DAT_PathFindingState.searchQueue.readIndex], -1 < tile && (tile < 0x13a10))) {
      local_4 = (int)DAT_PathFindingState.searchQueue.xQueue
                     [DAT_PathFindingState.searchQueue.readIndex];
      sVar2 = DAT_PathFindingState.searchQueue.yQueue[DAT_PathFindingState.searchQueue.readIndex];
      DAT_PathFindingState.searchQueue.currentDistance =
           (int)DAT_TileMapState.CertainPathLayer[tile];
      if (0x13a10 < DAT_PathFindingState.searchQueue.currentDistance) {
        return 0;
      }
      if (param_4 < DAT_PathFindingState.searchQueue.currentDistance) {
        return 0;
      }
      iVar8 = 0;
      iVar5 = (int)DAT_TileMapState.EntityLayer[tile];
      if (DAT_TileMapState.EntityLayer[tile] != 0) {
        while (iVar8 = iVar8 + 1, iVar8 < 10) {
          if (DAT_EntityState.entityArray[iVar5].owner == playerID) {
            switch(DAT_EntityState.entityArray[iVar5].entityType) {
            case ET_BRAZIER:
              if ((DAT_GameCore.gameMode_2 == GM_SIEGE_THAT) &&
                 (DAT_EntityState.entityArray[iVar5].logicalState != 3)) {
                if (param_5 == 0) {
                  return 1;
                }
                local_8 = 0;
                y = 0;
                Buildings::BuildingsState::getBuildingCost
                          (&DAT_BuildingsState,M_MAPPER_BRAZIER,&local_8,(int *)&y);
                piVar1 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                         startResources + 0xf;
                *piVar1 = *piVar1 + y;
              }
            case ET_FLAG_1:
            case ET_FLAG_4:
            case ET_FLAG_2:
            case ET_FLAG_3:
            case ET_HEADS_ON_SPIKES:
              if (param_5 == 0) {
                return 1;
              }
              Entities::EntityState::destroyEntitiesOnTile(&DAT_EntityState,tile);
            }
          }
          iVar4 = (int)DAT_EntityState.entityArray[iVar5].nextEntityOnThisTileByID;
          if ((iVar5 == iVar4) || (iVar5 = iVar4, iVar4 == 0)) break;
        }
      }
      psVar6 = &DAT_TerrainDefinedData.clockwiseCardinalTranslationMatrix[0].short.yOffset;
      paiVar7 = DAT_TileMapState.directionTranslationMatrix + sVar2;
      do {
        iVar5 = (*paiVar7)[0] + tile;
        if ((DAT_TileMapState.WalkLayer[iVar5] != DAT_PathFindingState.searchGeneration) &&
           ((DAT_TileMapState.LogicLayer[iVar5] & 0x30) == 0)) {
          DAT_TileMapState.CertainPathLayer[iVar5] =
               (short)DAT_PathFindingState.searchQueue.currentDistance + 1;
          DAT_TileMapState.WalkLayer[iVar5] = (short)DAT_PathFindingState.searchGeneration;
          DAT_PathFindingState.searchQueue.xQueue[DAT_PathFindingState.searchQueue.writeIndex] =
               ((Point8ShortXY *)(psVar6 + -2))->xOffset + (short)local_4;
          DAT_PathFindingState.searchQueue.yQueue[DAT_PathFindingState.searchQueue.writeIndex] =
               *psVar6 + sVar2;
          DAT_PathFindingState.searchQueue.tilesQueue[DAT_PathFindingState.searchQueue.writeIndex] =
               iVar5;
          DAT_PathFindingState.searchQueue.writeIndex =
               DAT_PathFindingState.searchQueue.writeIndex + 1;
          if (0x13a0f < DAT_PathFindingState.searchQueue.writeIndex) {
            DAT_PathFindingState.searchQueue.writeIndex = 0;
          }
        }
        psVar6 = psVar6 + 8;
        paiVar7 = (int (*) [8])(*paiVar7 + 2);
      } while ((int)psVar6 < 0xb4908c);
      DAT_PathFindingState.searchQueue.readIndex = DAT_PathFindingState.searchQueue.readIndex + 1;
      if (0x13a0f < DAT_PathFindingState.searchQueue.readIndex) {
        DAT_PathFindingState.searchQueue.readIndex = 0;
      }
      if (DAT_PathFindingState.searchQueue.readIndex == DAT_PathFindingState.searchQueue.writeIndex)
      {
        return 0;
      }
    }
  }
  return 0;
}


// ================= _HoldStrong::Map::TileMapState::validateWallPlacementAtTile @ 004f94a0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::validateWallPlacementAtTile
          (TileMapState *this,int playerID,uint x,uint y,MappersEnum param_4)

{
  uint uVar1;
  BOOLEnum BVar2;
  int iVar3;
  int iVar4;
  
  DAT_TileMapState.illegalBuild = TRUE;
  iVar4 = DAT_ViewportRenderState.translationMatrix[y].addXgetTile + x;
  uVar1 = DAT_TileMapState.LogicLayer[iVar4];
  if ((((((uVar1 & 0x100) == 0) || ('\v' < (char)DAT_TileMapState.DamageLayer[iVar4])) &&
       ((uVar1 & 0x400) == 0)) &&
      ((DAT_TileMapState.BuildingLayer[iVar4] == 0 && ((uVar1 & 0x14) == 0)))) &&
     ((uVar1 & 0x60300081) == 0)) {
    BVar2 = Navigation::PathFindingState::isEnemyTooCloseUnk(&DAT_PathFindingState,playerID,x,y,5);
    if (BVar2 == FALSE) {
      iVar3 = Navigation::PathFindingState::findSomeSuitableLocationUnk
                        (&DAT_PathFindingState,playerID,x,y,2);
      if (iVar3 == 0) {
                    /* crenelations? */
        if ((DAT_TileMapState.UnitLayer[iVar4] != 0) &&
           ((DAT_TileMapState.LogicLayer[iVar4] & 0x100U) == 0)) {
          if (((undefined2)param_4 == M_MAPPER_CRENAL) || ((undefined2)param_4 == M_MAPPER_CRENAL2))
          {
            DAT_UnitsState.units[(short)DAT_TileMapState.UnitLayer[iVar4]].logicalState = ULS_REMOVE
            ;
          }
        }
        DAT_TileMapState.illegalBuild = FALSE;
      }
    }
  }
  return;
}


// ================= _HoldStrong::Map::TileMapState::placeWalls @ 00502f30 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::TileMapState::placeWalls
          (TileMapState *this,int playerID,uint x1,uint y1,uint x2,uint y2,MappersEnum wallType,
          int tileCountUnk)

{
  ushort uVar1;
  bool bVar2;
  bool bVar3;
  BOOLEnum BVar4;
  uint uVar5;
  int iVar6;
  int iVar7;
  uint local_28;
  int *local_24;
  int local_20;
  int local_1c;
  uint local_18;
  int local_14;
  int local_10;
  int _normalWallCountUnk;
  int local_8;
  
  local_14 = 0;
  _normalWallCountUnk = 0;
  local_8 = 0;
  validateWallBuildPath(&DAT_TileMapState,playerID,x1,y1,x2,y2,wallType);
  if (DAT_TileMapState.illegalBuild == FALSE) {
    DAT_TileMapState.constructionTileCount =
         Game::GameStateStructures::getWallTilesThatCanBeBuilt(&DAT_GameState,playerID,4);
    local_10 = 2;
    if ((undefined2)wallType == M_MAPPER_STAIR) {
      local_14 = DAT_TileMapState.field119_0x554924;
    }
    if (playerID == DAT_GameSynchronyState.currentPlayerSlotID) {
      WallAndPitchState::resetWallPlacementInfo(&DAT_WallAndPitchState);
    }
    local_20 = y1 - y2;
    local_1c = y2 - y1;
    local_28 = x2 - x1;
    local_24 = &DAT_ViewportRenderState.translationMatrix[y1].addXgetTile;
    local_18 = x1;
    x1 = x1 - x2;
    do {
      if (((undefined2)wallType == M_MAPPER_STAIR) && (local_14 < 0x18)) goto LAB_00503440;
      if ((tileCountUnk <= local_8) ||
         (DAT_TileMapState.constructionTileCount < _normalWallCountUnk)) break;
      local_8 = local_8 + 1;
      iVar6 = *local_24 + local_18;
      bVar3 = false;
      if (((undefined2)wallType == M_MAPPER_STAIR) &&
         ((DAT_TileMapState.LogicLayer[iVar6] & 0x100U) != 0)) goto LAB_00503440;
      bVar2 = false;
      if (((undefined2)wallType == M_MAPPER_WALL) &&
         ((DAT_TileMapState.LogicLayer[iVar6] & 0x200U) != 0)) {
        bVar2 = true;
      }
      if ((((DAT_TileMapState.LogicLayer[iVar6] & 0x100U) == 0) ||
          (DAT_TileMapState.DamageLayer[iVar6] != 0)) || (bVar2)) {
        if (playerID == DAT_GameSynchronyState.currentPlayerSlotID) {
          WallAndPitchState::addWallPlacementInfoForTile(&DAT_WallAndPitchState,iVar6);
        }
        if ((DAT_TileMapState.DamageLayer[iVar6] != 0) || (bVar2)) {
          DAT_TileMapState.DamageLayer[iVar6] = 0;
          DAT_TileMapState.HeightLayer[iVar6] = DAT_TileMapState.DefaultHeightLayer[iVar6];
          if (bVar2) {
            DAT_TileMapState.LogicLayer[iVar6] =
                 DAT_TileMapState.LogicLayer[iVar6] & 0xffbffdffU | 0x100;
          }
        }
        if ((undefined2)wallType == M_MAPPER_WALL) {
          DAT_TileMapState.HeightLayer[iVar6] = DAT_TileMapState.HeightLayer[iVar6] + 0x5a;
LAB_005031c3:
          if (bVar2) goto LAB_005031c7;
          _normalWallCountUnk = _normalWallCountUnk + 1;
          DAT_TileMapState.LogicLayer[iVar6] =
               DAT_TileMapState.LogicLayer[iVar6] & 0xfff0ffffU | 0x100;
          uVar1 = DAT_TileMapState.UnitLayer[iVar6];
          if ((uVar1 != 0) && (DAT_UnitsState.units[(short)uVar1].unitType == UT_CHICKEN)) {
            DAT_UnitsState.units[(short)uVar1].state.generic = US_DISAPPEAR;
            DAT_UnitsState.units[(short)uVar1].updateTickTracker = 0;
            DAT_UnitsState.units[(short)uVar1].disappearFadeAlphaCountdown = 0;
          }
          if ((DAT_TileMapState.LogicLayer[iVar6] & 8U) != 0) {
            DAT_TileMapState.LogicLayer[iVar6] = DAT_TileMapState.LogicLayer[iVar6] & 0xfffffff7;
            DAT_TileMapState.HeightLayer[iVar6] = DAT_TileMapState.HeightLayer[iVar6] + 4;
          }
          if (((DAT_TileMapState.LogicLayer[iVar6] & 0x1000U) != 0) &&
             (iVar7 = (int)(short)DAT_TileMapState.OrganismLayer[iVar6], iVar7 < 2000)) {
            switch(DAT_LandscapeState.trees[iVar7].treeType) {
            case 5:
            case 6:
            case 7:
            case 8:
            case 9:
            case 10:
            case 0xb:
            case 0xc:
            case 0xd:
            case 0xe:
            case 0x10:
            case 0x11:
            case 0x12:
            case 0x13:
              DAT_LandscapeState.trees[iVar7].state = 3;
            }
          }
          if (((undefined2)wallType == M_MAPPER_WOODWALL) || (bVar3)) {
            DAT_TileMapState.LogicLayer[iVar6] = DAT_TileMapState.LogicLayer[iVar6] | 0x10000;
          }
          DAT_TileMapState.WallOwnerLayer[iVar6] =
               DAT_TileMapState.WallOwnerLayer[iVar6] & 0xf8 | (char)playerID - 1U;
        }
        else {
          if ((undefined2)wallType == M_MAPPER_WOODWALL) {
            DAT_TileMapState.HeightLayer[iVar6] = DAT_TileMapState.HeightLayer[iVar6] + 0x3c;
            goto LAB_005031c3;
          }
          if ((undefined2)wallType == M_MAPPER_CRENAL) {
            DAT_TileMapState.LogicLayer[iVar6] = DAT_TileMapState.LogicLayer[iVar6] | 0x200;
            BVar4 = hasOnlyTowerNeighborsNoWalls(&DAT_TileMapState,iVar6,y1);
            if (BVar4 == FALSE) {
              DAT_TileMapState.HeightLayer[iVar6] = DAT_TileMapState.HeightLayer[iVar6] + 0x62;
            }
            else {
              DAT_TileMapState.HeightLayer[iVar6] = DAT_TileMapState.HeightLayer[iVar6] + 0x44;
            }
            bVar3 = BVar4 != FALSE;
            if (((local_18 & 1) == 0) || ((y1 & 1) != 0)) {
              if (((local_18 & 1) == 0) && ((y1 & 1) != 0)) {
                DAT_TileMapState.LogicLayer[iVar6] = DAT_TileMapState.LogicLayer[iVar6] | 0x400000;
              }
            }
            else {
              DAT_TileMapState.LogicLayer[iVar6] = DAT_TileMapState.LogicLayer[iVar6] | 0x400000;
            }
            goto LAB_005031c3;
          }
          if ((undefined2)wallType != M_MAPPER_STAIR) goto LAB_005031c3;
                    /* --stairs code-- */
          iVar7 = (local_14 - (uint)DAT_TileMapState.HeightLayer[iVar6]) + -0x10;
          if (0 < iVar7) {
                    /* Sets actual steps tiles */
            DAT_TileMapState.LogicLayer[iVar6] = DAT_TileMapState.LogicLayer[iVar6] | 0x800;
            DAT_TileMapState.HeightLayer[iVar6] = DAT_TileMapState.HeightLayer[iVar6] + (char)iVar7;
            goto LAB_005031c3;
          }
LAB_005031c7:
          if (!bVar2) goto LAB_005032fa;
        }
        Navigation::PathFindingState::updatePathLinkagesInAllEightDirections
                  (&DAT_PathFindingState,y1,iVar6);
        clearMoat(&DAT_TileMapState,iVar6);
        Navigation::PathFindingState::updateWalkAndPathLayer(&DAT_PathFindingState,7,local_18,y1);
      }
LAB_005032fa:
      uVar5 = x1;
      if ((int)local_18 < (int)x2) {
        uVar5 = local_28;
      }
      iVar6 = local_20;
      if ((int)y1 < (int)y2) {
        iVar6 = local_1c;
      }
      if ((undefined2)wallType == M_MAPPER_STAIR) {
        if (iVar6 < (int)uVar5) {
          if ((int)local_18 < (int)x2) {
            x1 = x1 + 1;
            local_18 = local_18 + 1;
            local_28 = local_28 - 1;
          }
          else {
            x1 = x1 - 1;
            local_18 = local_18 - 1;
            local_28 = local_28 + 1;
          }
        }
        else if (iVar6 < 1) {
          local_10 = local_10 + -1;
        }
        else if ((int)y1 < (int)y2) {
          y1 = y1 + 1;
          local_24 = local_24 + 3;
          local_20 = local_20 + 1;
          local_1c = local_1c + -1;
        }
        else {
          y1 = y1 - 1;
          local_24 = local_24 + -3;
          local_20 = local_20 + -1;
          local_1c = local_1c + 1;
        }
      }
      else {
        iVar7 = 1;
        if (uVar5 != 0) {
          if ((int)local_18 < (int)x2) {
            x1 = x1 + 1;
            local_28 = local_28 - 1;
          }
          else {
            x1 = x1 - 1;
            iVar7 = -1;
            local_28 = local_28 + 1;
          }
          local_18 = local_18 + iVar7;
        }
        if (iVar6 != 0) {
          if ((int)y1 < (int)y2) {
            y1 = y1 + 1;
            local_24 = local_24 + 3;
            local_20 = local_20 + 1;
            local_1c = local_1c + -1;
          }
          else {
            y1 = y1 - 1;
            local_24 = local_24 + -3;
            local_20 = local_20 + -1;
            local_1c = local_1c + 1;
          }
        }
        if ((local_18 == x2) && (y1 == y2)) {
          local_10 = local_10 + -1;
        }
      }
      if (0xf < local_14) {
        local_14 = local_14 + -0x10;
      }
    } while (((local_18 != x2) || (y1 != y2)) || (local_10 != 0));
    if ((undefined2)wallType == M_MAPPER_WOODWALL) {
      iVar6 = 0;
      iVar7 = _normalWallCountUnk;
    }
    else {
LAB_00503440:
      iVar7 = 0;
      iVar6 = _normalWallCountUnk;
    }
    Buildings::BuildingsState::processWallBuildingLoss(&DAT_BuildingsState,playerID,iVar6,iVar7,0);
    DAT_PathFindingState.toggleUpdateSeparateAreaTileMap = 1;
    DAT_TileMapState.field204_0x554a30 = 1;
    UI::MinimapViewState::triggerMinimapRedraw(&DAT_MinimapViewState);
  }
  return;
}

