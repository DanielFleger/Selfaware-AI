
// ================= _HoldStrong::Rendering::ViewportBasedTileNumber @ 004b2a60 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __cdecl _HoldStrong::Rendering::ViewportBasedTileNumber(void)

{
  int iVar1;
  
  iVar1 = 8;
  if (DAT_TileMapState.mapOrientation != 0) {
    if (DAT_TileMapState.mapOrientation == 6) {
      iVar1 = 0x13a18;
    }
    else if (DAT_TileMapState.mapOrientation == 4) {
      iVar1 = 0x27428;
    }
    else if (DAT_TileMapState.mapOrientation == 2) {
      iVar1 = 0x3ae38;
    }
  }
  return DAT_ViewportRenderState.screenPointToTileNumber
         [((int)(DAT_ViewportRenderState.viewportState.viewportX +
                (DAT_ViewportRenderState.viewportState.viewportX >> 0x1f & 0x1fU)) >> 5) +
          ((int)DAT_ViewportRenderState.viewportState.mbr_0xb0 / 2 +
          ((int)(DAT_ViewportRenderState.viewportState.viewportY +
                (DAT_ViewportRenderState.viewportState.viewportY >> 0x1f & 0xfU)) >> 4)) * 0x191 +
          DAT_ViewportRenderState.viewportState.mbr_0xac + iVar1 + -8];
}


// ================= _HoldStrong::Rendering::ViewportRenderState::setTileSystemMemoryLookupArrays @ 004e2050 =================

/* WARNING: Function: __alloca_probe replaced with injection: alloca_probe */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Rendering::ViewportRenderState::setTileSystemMemoryLookupArrays
          (ViewportRenderState *this)

{
  int *piVar1;
  int *piVar2;
  int *piVar3;
  int iVar4;
  int iVar5;
  int iVar6;
  int iVar7;
  int iVar8;
  int _countdownBy1_199;
  int _countdown_by2_398;
  int _200;
  int _79600;
  int _stack [160001];
  
  DAT_ViewportRenderState.translationTracker1 = 0;
  piVar1 = _stack;
  for (iVar4 = 160000; iVar4 != 0; iVar4 = iVar4 + -1) {
    *piVar1 = 0;
    piVar1 = piVar1 + 1;
  }
  _countdownBy1_199 = 199;
  iVar4 = 2;
  iVar8 = 0;
  _countdown_by2_398 = 0x18e;
  piVar1 = &DAT_ViewportRenderState.translationMatrix[0].firstTileOfRow;
  do {
    ((TranslationMatrixTriplet *)(piVar1 + -1))->distanceToCenter = _countdown_by2_398 / 2;
    *piVar1 = DAT_ViewportRenderState.translationTracker1;
    piVar1[1] = DAT_ViewportRenderState.translationTracker1 - _countdown_by2_398 / 2;
    if (0 < iVar4) {
      piVar2 = _stack + _countdownBy1_199 + iVar8;
      iVar5 = iVar4;
      do {
        *piVar2 = DAT_ViewportRenderState.translationTracker1;
        piVar2 = piVar2 + 1;
        DAT_ViewportRenderState.translationTracker1 =
             DAT_ViewportRenderState.translationTracker1 + 1;
        iVar5 = iVar5 + -1;
      } while (iVar5 != 0);
    }
    _countdown_by2_398 = _countdown_by2_398 + -2;
    _countdownBy1_199 = _countdownBy1_199 + -1;
    iVar8 = iVar8 + 400;
    iVar4 = iVar4 + 2;
    piVar1 = piVar1 + 3;
  } while (iVar8 < 80000);
                    /* *** change of meaning *** */
  _countdown_by2_398 = 80000;
  iVar8 = 400 - iVar4;
  piVar1 = &DAT_ViewportRenderState.translationMatrix[200].firstTileOfRow;
  do {
    _countdownBy1_199 = _countdownBy1_199 + 1;
    iVar8 = iVar8 + 2;
    iVar4 = iVar4 + -2;
    ((TranslationMatrixTriplet *)(piVar1 + -1))->distanceToCenter = iVar8 / 2;
    *piVar1 = DAT_ViewportRenderState.translationTracker1;
    piVar1[1] = DAT_ViewportRenderState.translationTracker1 - iVar8 / 2;
    if (0 < iVar4) {
      piVar2 = _stack + _countdown_by2_398 + _countdownBy1_199;
      iVar5 = iVar4;
      do {
        *piVar2 = DAT_ViewportRenderState.translationTracker1;
        piVar2 = piVar2 + 1;
        DAT_ViewportRenderState.translationTracker1 =
             DAT_ViewportRenderState.translationTracker1 + 1;
        iVar5 = iVar5 + -1;
      } while (iVar5 != 0);
    }
    _countdown_by2_398 = _countdown_by2_398 + 400;
    piVar1 = piVar1 + 3;
  } while (_countdown_by2_398 < 160000);
  DAT_ViewportRenderState.translationResult1 = (400 - iVar4) / 2;
  DAT_ViewportRenderState.translationResult2 =
       DAT_ViewportRenderState.translationTracker1 - DAT_ViewportRenderState.translationResult1;
  DAT_ViewportRenderState.field9_0x4e5e0 = 0;
  DAT_ViewportRenderState.field10_0x4e5e4 = 0;
  DAT_ViewportRenderState.field11_0x4e5e8 = 0;
  DAT_ViewportRenderState.field12_0x4e5ec = 0;
  DAT_ViewportRenderState.field13_0x4e5f0 = 0;
  DAT_ViewportRenderState.field14_0x4e5f4 = 0;
  DAT_ViewportRenderState.field15_0x4e5f8 = 0;
  DAT_ViewportRenderState.field16_0x4e5fc = 0;
  _200 = 200;
  _countdownBy1_199 = 0;
  _79600 = 0x136f0;
  piVar1 = DAT_ViewportRenderState.screenPointToTileNumber;
  iVar4 = 8;
  do {
    iVar5 = iVar4;
    iVar7 = 200;
    piVar3 = piVar1 + 200;
    piVar2 = piVar1;
    iVar4 = _countdownBy1_199;
    iVar8 = _79600;
    do {
      *piVar2 = _stack[iVar8 + iVar4];
      iVar7 = iVar7 + -1;
      piVar2 = piVar2 + 1;
      iVar4 = iVar4 + 1;
      iVar8 = iVar8 + -400;
    } while (0 < iVar7);
    _79600 = _79600 + 400;
    piVar1 = piVar1 + 0x191;
    iVar7 = 200;
    iVar4 = _countdownBy1_199;
    iVar8 = _79600;
    do {
      *piVar3 = _stack[iVar8 + iVar4];
      iVar7 = iVar7 + -1;
      piVar3 = piVar3 + 1;
      iVar4 = iVar4 + 1;
      iVar8 = iVar8 + -400;
    } while (-1 < iVar7);
    _200 = _200 + -1;
    _countdownBy1_199 = _countdownBy1_199 + 1;
    iVar4 = iVar5 + 0x191;
  } while (0 < _200);
  iVar4 = 200;
  piVar1 = DAT_ViewportRenderState.screenPointToTileNumber + iVar5 + 0x189;
  iVar8 = 0x26f70;
  do {
    *piVar1 = _stack[iVar8 + _countdownBy1_199];
    iVar4 = iVar4 + -1;
    piVar1 = piVar1 + 1;
    _countdownBy1_199 = _countdownBy1_199 + 1;
    iVar8 = iVar8 + -400;
  } while (0 < iVar4);
  _countdownBy1_199 = 399;
  _79600 = 0x26f70;
  piVar1 = DAT_ViewportRenderState.screenPointToTileNumber + iVar5 + 0x251;
  _countdown_by2_398 = 200;
  iVar4 = iVar5 + 0x259;
  iVar8 = 199;
  do {
    iVar7 = iVar4;
    _200 = 200;
    piVar3 = piVar1 + 200;
    piVar2 = piVar1;
    iVar4 = iVar8;
    iVar5 = _79600;
    do {
      *piVar2 = _stack[iVar5 + iVar4];
      piVar2 = piVar2 + 1;
      iVar4 = iVar4 + -1;
      iVar5 = iVar5 + -400;
      _200 = _200 + -1;
    } while (_200 != 0);
    iVar5 = iVar8 + 1;
    _200 = (iVar5 - iVar8) + 199;
    iVar8 = ((iVar5 - iVar8) + _countdownBy1_199) * 400;
    piVar1 = piVar1 + 0x191;
    iVar4 = iVar5;
    do {
      iVar8 = iVar8 + -400;
      *piVar3 = _stack[iVar8 + iVar4];
      piVar3 = piVar3 + 1;
      iVar4 = iVar4 + -1;
      _200 = _200 + -1;
    } while (-1 < _200);
    _countdownBy1_199 = _countdownBy1_199 + -1;
    _79600 = _79600 + -400;
    _countdown_by2_398 = _countdown_by2_398 + -1;
    iVar4 = iVar7 + 0x191;
    iVar8 = iVar5;
  } while (_countdown_by2_398 != 0);
  iVar4 = _countdownBy1_199 * 400;
  iVar8 = 200;
  piVar1 = DAT_ViewportRenderState.screenPointToTileNumber + iVar7 + 0x189;
  do {
    *piVar1 = _stack[iVar4 + iVar5];
    piVar1 = piVar1 + 1;
    iVar5 = iVar5 + -1;
    iVar4 = iVar4 + -400;
    iVar8 = iVar8 + -1;
  } while (iVar8 != 0);
  iVar5 = 199;
  iVar4 = 80000;
  piVar1 = DAT_ViewportRenderState.screenPointToTileNumber + iVar7 + 0x251;
  iVar8 = iVar7 + 0x259;
  do {
    iVar6 = iVar8;
    iVar7 = 200;
    piVar3 = piVar1 + 200;
    piVar2 = piVar1;
    iVar8 = iVar4;
    do {
      *piVar2 = _stack[iVar5 + iVar8 + iVar7];
      iVar7 = iVar7 + -1;
      piVar2 = piVar2 + 1;
      iVar8 = iVar8 + 400;
    } while (0 < iVar7);
    iVar4 = iVar4 + -400;
    iVar7 = 200;
    piVar1 = piVar1 + 0x191;
    iVar8 = iVar4;
    do {
      *piVar3 = _stack[iVar5 + iVar8 + iVar7];
      piVar3 = piVar3 + 1;
      iVar8 = iVar8 + 400;
      iVar7 = iVar7 + -1;
    } while (-1 < iVar7);
    iVar5 = iVar5 + -1;
    iVar8 = iVar6 + 0x191;
  } while (0 < iVar4);
  iVar4 = 200;
  iVar8 = 0;
  piVar1 = DAT_ViewportRenderState.screenPointToTileNumber + iVar6 + 0x189;
  do {
    *piVar1 = _stack[iVar8 + -1 + iVar4];
    iVar4 = iVar4 + -1;
    piVar1 = piVar1 + 1;
    iVar8 = iVar8 + 400;
  } while (0 < iVar4);
  _countdownBy1_199 = 0;
  _79600 = 0;
  piVar1 = DAT_ViewportRenderState.screenPointToTileNumber + iVar6 + 0x251;
  iVar4 = 200;
  iVar8 = iVar6 + 0x259;
  do {
    iVar7 = iVar8;
    iVar6 = 200;
    piVar3 = piVar1 + 200;
    piVar2 = piVar1;
    iVar8 = iVar4;
    iVar5 = _79600;
    do {
      *piVar2 = _stack[iVar5 + iVar8];
      iVar6 = iVar6 + -1;
      piVar2 = piVar2 + 1;
      iVar8 = iVar8 + 1;
      iVar5 = iVar5 + 400;
    } while (0 < iVar6);
    iVar5 = iVar4 + -1;
    iVar8 = ((iVar5 - iVar4) + 1 + _countdownBy1_199) * 400;
    _200 = 200;
    piVar1 = piVar1 + 0x191;
    iVar4 = iVar5;
    do {
      *piVar3 = _stack[iVar8 + iVar4];
      piVar3 = piVar3 + 1;
      iVar4 = iVar4 + 1;
      iVar8 = iVar8 + 400;
      _200 = _200 + -1;
    } while (-1 < _200);
    _countdownBy1_199 = _countdownBy1_199 + 1;
    _79600 = _79600 + 400;
    iVar4 = iVar5;
    iVar8 = iVar7 + 0x191;
  } while (0 < iVar5);
  iVar4 = _countdownBy1_199 * 400;
  iVar8 = 200;
  piVar1 = DAT_ViewportRenderState.screenPointToTileNumber + iVar7 + 0x189;
  do {
    *piVar1 = _stack[iVar4 + iVar5];
    iVar8 = iVar8 + -1;
    piVar1 = piVar1 + 1;
    iVar5 = iVar5 + 1;
    iVar4 = iVar4 + 400;
  } while (0 < iVar8);
  iVar4 = 0x21aec98;
  piVar1 = _stack;
  iVar8 = 400;
  do {
    iVar5 = 0;
    do {
      *(bool *)(iVar4 + iVar5) = 0 < *piVar1;
      iVar5 = iVar5 + 1;
      piVar1 = piVar1 + 1;
    } while (iVar5 < 400);
    iVar4 = iVar4 + 400;
    iVar8 = iVar8 + -1;
  } while (iVar8 != 0);
  return;
}


// ================= _HoldStrong::Rendering::ViewportRenderState::computeMouseTileFromScreenPosition @ 004e5ed0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Rendering::ViewportRenderState::computeMouseTileFromScreenPosition
          (ViewportRenderState *this,int param_1,int param_2)

{
  uint uVar1;
  int iVar2;
  int iVar3;
  int iVar4;
  int iVar5;
  int iVar6;
  uint uVar7;
  int iVar8;
  int iVar9;
  int local_18;
  int local_10;
  
  iVar6 = param_2 + -8;
  iVar9 = 0;
  local_18 = 8;
  DAT_ViewportRenderState.viewportState.field27_0x6c = 0;
  DAT_ViewportRenderState.viewportState.field24_0x60 = 0;
  DAT_ViewportRenderState.viewportState.mouseX = 0;
  DAT_ViewportRenderState.viewportState.mouseY = 0;
  if (DAT_ViewportRenderState.viewportState.field0_0x0 == 0) {
    DAT_ViewportRenderState.viewportState.field24_0x60 = 0;
    DAT_ViewportRenderState.viewportState.mouseX = 0;
    DAT_ViewportRenderState.viewportState.mouseY = 0;
    DAT_ViewportRenderState.viewportState.field27_0x6c = 0;
    return;
  }
  if (DAT_ViewportRenderState.viewportState.isZoomedOutUnk == 0) {
    uVar7 = DAT_ViewportRenderState.viewportState.viewportX & 0x8000001f;
    if ((int)uVar7 < 0) {
      uVar7 = (uVar7 - 1 | 0xffffffe0) + 1;
    }
    iVar8 = (uVar7 - DAT_ViewportRenderState.windowX) + param_1;
  }
  else {
    uVar7 = DAT_ViewportRenderState.viewportState.viewportX & 0x8000001f;
    if ((int)uVar7 < 0) {
      uVar7 = (uVar7 - 1 | 0xffffffe0) + 1;
    }
    iVar8 = (uVar7 + param_1 * 2) - DAT_ViewportRenderState.windowX;
  }
  if (DAT_TileMapState.mapOrientation == 0) {
    local_18 = 8;
  }
  else if (DAT_TileMapState.mapOrientation == 6) {
    local_18 = 0x13a18;
  }
  else if (DAT_TileMapState.mapOrientation == 4) {
    local_18 = 0x27428;
  }
  else if (DAT_TileMapState.mapOrientation == 2) {
    local_18 = 0x3ae38;
  }
  iVar2 = iVar6 - param_2;
  local_10 = param_2 + iVar6;
  do {
    if (((DAT_TileMapState.field93_0x5548c8 != 0) || (DAT_TileMapState.flatViewToggleValue2 != 0))
       && (iVar2 != -8)) break;
    if (DAT_ViewportRenderState.viewportState.isZoomedOutUnk == 0) {
      iVar4 = (DAT_ViewportRenderState.viewportState.viewportY - DAT_ViewportRenderState.windowY) +
              8 + iVar6;
      uVar7 = ((DAT_ViewportRenderState.viewportState.viewportY & 0x8000000fU) -
              DAT_ViewportRenderState.windowY) + -8 + iVar6;
      iVar3 = (param_1 - DAT_ViewportRenderState.windowX) +
              DAT_ViewportRenderState.viewportState.viewportX;
      iVar4 = ((int)(iVar3 + (iVar3 >> 0x1f & 0x1fU)) >> 5) +
              ((int)(iVar4 + (iVar4 >> 0x1f & 0xfU)) >> 4) * 0x191 + local_18;
    }
    else {
      iVar4 = ((param_1 * 2 + 0xa0) - DAT_ViewportRenderState.windowX) +
              DAT_ViewportRenderState.viewportState.viewportX;
      uVar7 = ((DAT_ViewportRenderState.viewportState.viewportY & 0x8000000fU) -
              DAT_ViewportRenderState.windowY) + local_10;
      iVar3 = (local_10 - DAT_ViewportRenderState.windowY) +
              DAT_ViewportRenderState.viewportState.viewportY;
      iVar4 = ((int)(iVar3 + (iVar3 >> 0x1f & 0xfU)) >> 4) * 0x191 +
              ((int)(iVar4 + (iVar4 >> 0x1f & 0x1fU)) >> 5) + local_18;
    }
    iVar3 = DAT_MapRenderDefinedData.field618_0xc24[uVar7 & 0xf][iVar8 >> 1 & 0xf];
    if (iVar3 == 1) {
      iVar4 = iVar4 + 200;
    }
    else if (iVar3 == 2) {
      iVar4 = iVar4 + 0xc9;
    }
    else if (iVar3 == 3) {
      iVar4 = iVar4 + 0x191;
    }
    iVar4 = DAT_ViewportRenderState.screenPointToTileNumber[iVar4 + -8];
    if ((DAT_TileMapState.LogicLayer[iVar4] & 0x30U) != 0) break;
    iVar3 = DAT_TileMapState.heightBasedScreenYOffset[DAT_TileMapState.HeightLayer[iVar4]];
    if ((DAT_TileMapState.LogicLayer[iVar4] & 0x10000000U) != 0) {
      iVar5 = Map::Buildings::BuildingsState::getBuildingHeightForBuildingID
                        ((int)(short)DAT_TileMapState.BuildingLayer[iVar4]);
      iVar3 = iVar3 + iVar5;
    }
    if (DAT_ViewportRenderState.viewportState.isZoomedOutUnk != 0) {
      iVar3 = iVar3 / 2;
    }
    if ((((iVar2 - iVar3) + 8 + param_2 <= param_2) || (DAT_TileMapState.field93_0x5548c8 != 0)) ||
       (DAT_TileMapState.flatViewToggleValue2 != 0)) {
      iVar9 = iVar4;
    }
    iVar6 = iVar6 + 1;
    local_10 = local_10 + 2;
    iVar2 = iVar2 + 1;
  } while (iVar2 < 0xff);
  DAT_ViewportRenderState.viewportState.field24_0x60 = iVar9;
  if ((DAT_TileMapState.PathConnectionLayer[iVar9] == 0) ||
     ((DAT_TileMapState.LogicLayer[iVar9] & 0x200U) != 0)) {
    uVar7 = DAT_TileMapState.field84_0x5548a4 + 4U & 0x80000007;
    if ((int)uVar7 < 0) {
      uVar7 = (uVar7 - 1 | 0xfffffff8) + 1;
    }
    uVar1 = DAT_TileMapState.LogicLayer[iVar9];
    iVar6 = DAT_TileMapState.directionTranslationMatrix
            [DAT_ViewportRenderState.tileTranslationMatrix_YComponent[iVar9]][uVar7] + iVar9;
    if ((uVar1 & 0x40000000) == 0) {
      if ((uVar1 & 0x200) == 0) {
        if ((uVar1 & 0x400) != 0) {
          switch(DAT_BuildingsState.buildings[(short)DAT_TileMapState.BuildingLayer[iVar9]].
                 buildingType) {
          case BT_MANORHOUSE:
          case BT_STONEKEEP:
          case BT_STRONGHOLD:
          case BT_KEEPFOUR:
          case BT_KEEPFIVE:
          case BT_TOWER:
          case BT_TOWER1:
          case BT_TOWER2:
          case BT_TOWER3:
          case BT_TOWER4:
          case BT_TOWER5:
            if ((DAT_TileMapState.LogicLayer[iVar6] & 0x10000000U) != 0) {
              DAT_ViewportRenderState.viewportState.field24_0x60 = iVar6;
            }
            goto LAB_004e621a;
          }
        }
        DAT_ViewportRenderState.viewportState.field24_0x60 = 0;
      }
      else if ((DAT_TileMapState.LogicLayer[iVar6] & 0x100U) != 0) {
        DAT_ViewportRenderState.viewportState.field24_0x60 = iVar6;
      }
    }
  }
LAB_004e621a:
  if (((DAT_TileMapState.LogicLayer[DAT_ViewportRenderState.viewportState.field24_0x60] &
       0x10000300U) != 0) &&
     ((DAT_TileMapState.LogicLayer[DAT_ViewportRenderState.viewportState.field24_0x60] & 2U) == 0))
  {
    DAT_ViewportRenderState.viewportState.field27_0x6c = 1;
  }
  DAT_ViewportRenderState.viewportState.somePitchDitchID = 0;
  DAT_ViewportRenderState.viewportState.mouseAtomRefFloorTile = iVar9;
  if (DAT_ViewportRenderState.viewportState.field24_0x60 == 0) {
    DAT_ViewportRenderState.viewportState.mouseY = 0;
    DAT_ViewportRenderState.viewportState.mouseX = 0;
    DAT_ViewportRenderState.viewportState.field27_0x6c = 0;
    DAT_ViewportRenderState.viewportState.field14_0x38 = 0;
    DAT_ViewportRenderState.viewportState.field16_0x40 = 0;
    DAT_ViewportRenderState.viewportState.field15_0x3c = 0;
  }
  else {
    DAT_ViewportRenderState.viewportState.mouseY =
         (int)DAT_ViewportRenderState.tileTranslationMatrix_YComponent
              [DAT_ViewportRenderState.viewportState.field24_0x60];
    DAT_ViewportRenderState.viewportState.mouseX =
         DAT_ViewportRenderState.viewportState.field24_0x60 -
         DAT_ViewportRenderState.translationMatrix[DAT_ViewportRenderState.viewportState.mouseY].
         addXgetTile;
    iVar6 = DAT_ViewportRenderState.viewportState.field24_0x60;
    if (DAT_TileMapState.flatViewToggleValue1 != 0) {
      iVar6 = DAT_ViewportRenderState.viewportState.mouseTile;
    }
    DAT_ViewportRenderState.viewportState.field14_0x38 =
         DAT_TileMapState.LogicLayer[iVar6] & 0x40000000;
    DAT_ViewportRenderState.viewportState.field16_0x40 = DAT_TileMapState.LogicLayer[iVar6] & 0x4000
    ;
    iVar9 = Map::TileMapState::returnOwnedMoatAtTile(&DAT_TileMapState,iVar6);
    if (iVar9 == 0) {
      DAT_ViewportRenderState.viewportState.field14_0x38 = 0;
      DAT_ViewportRenderState.viewportState.field16_0x40 = 0;
    }
    DAT_ViewportRenderState.viewportState.field15_0x3c =
         DAT_ViewportRenderState.viewportState.field14_0x38;
    if (DAT_GameState.mapAndTime.playerTeams[(char)DAT_TileMapState.moats[iVar9].owner] ==
        DAT_GameState.mapAndTime.playerTeams[DAT_GameSynchronyState.currentPlayerSlotID]) {
      DAT_ViewportRenderState.viewportState.field14_0x38 = 0;
    }
    else {
      DAT_ViewportRenderState.viewportState.field16_0x40 = 0;
      DAT_ViewportRenderState.viewportState.field15_0x3c = 0;
    }
    if ((DAT_TileMapState.LogicLayer[iVar6] & 8) != 0) {
      DAT_ViewportRenderState.viewportState.somePitchDitchID =
           Map::TileMapState::getPitchDitchIDForTile(&DAT_TileMapState,iVar6);
      return;
    }
  }
  return;
}


// ================= _HoldStrong::Map::Units::UnitsState::setMoveDelayForUnitsOnSameTiles @ 0052f260 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Units::UnitsState::setMoveDelayForUnitsOnSameTiles
          (UnitsState *this,int unitID,int unitIDCurrentTilePosition)

{
  short sVar1;
  bool bVar2;
  int iVar3;
  int iVar4;
  int iVar5;
  ushort uVar6;
  int _lowestMovementSpeed;
  ushort _unitIDArray [2010];
  uint _stackCanaries;
  
  _stackCanaries = MSVC_SecurityCookie ^ (uint)&_lowestMovementSpeed;
  sVar1 = DAT_UnitsState.units[unitID].unknownTestAgainst0_2;
  _lowestMovementSpeed = 0x14;
  DAT_UnitsState.units[unitID].unitOrderWhenOnSameTile = 0;
  if (sVar1 == 0) {
    DAT_UnitsState.units[unitID].field43_0x5a = 0;
                    /* if current tile position is not occupied */
    uVar6 = (ushort)unitID;
    if (DAT_TileMapState.UnitLayer[unitIDCurrentTilePosition] == 0) {
      DAT_TileMapState.UnitLayer[unitIDCurrentTilePosition] = uVar6;
      DAT_UnitsState.units[unitID].nextUnitOnTheSameTile = 0;
    }
    else {
                    /* if current tile position is occupied */
      bVar2 = false;
      iVar5 = (int)(short)DAT_TileMapState.UnitLayer[unitIDCurrentTilePosition];
      iVar3 = 0;
      do {
        if ((unitID < iVar5) && (!bVar2)) {
          _unitIDArray[iVar3] = uVar6;
          iVar3 = iVar3 + 1;
          bVar2 = true;
        }
        _unitIDArray[iVar3] = (ushort)iVar5;
        iVar5 = (int)(short)DAT_UnitsState.units[iVar5].nextUnitOnTheSameTile;
      } while ((0 < iVar5) && (iVar3 = iVar3 + 1, iVar3 < 2000));
      iVar5 = iVar3 + 1;
      if (!bVar2) {
        _unitIDArray[iVar5] = uVar6;
        iVar5 = iVar3 + 2;
      }
      _unitIDArray[iVar5] = 0;
      DAT_TileMapState.UnitLayer[unitIDCurrentTilePosition] = _unitIDArray[0];
      DAT_UnitsState.units[(short)_unitIDArray[0]].unitOrderWhenOnSameTile = 0;
      iVar5 = 1;
      iVar3 = (int)(short)_unitIDArray[0];
      do {
        iVar4 = (int)(short)_unitIDArray[iVar5];
        DAT_UnitsState.units[iVar3].nextUnitOnTheSameTile = _unitIDArray[iVar5];
        if (iVar4 < 1) break;
        DAT_UnitsState.units[iVar4].unitOrderWhenOnSameTile = (short)iVar5;
        iVar5 = iVar5 + 1;
        iVar3 = iVar4;
      } while (iVar5 < 0x7d1);
      iVar3 = 0;
      do {
        iVar5 = (int)(short)_unitIDArray[iVar3];
        if (iVar5 < 1) break;
        if ((DAT_UnitsState.units[iVar5].tunnelerFinishedDigging == 2) &&
           (iVar5 = (int)DAT_UnitsState.units[iVar5].movementSpeed, iVar5 < _lowestMovementSpeed)) {
          _lowestMovementSpeed = iVar5;
        }
        iVar3 = iVar3 + 1;
      } while (iVar3 < 2000);
      iVar3 = 0;
      do {
        iVar5 = (int)(short)_unitIDArray[iVar3];
        if (iVar5 < 1) break;
        if ((DAT_UnitsState.units[iVar5].tunnelerFinishedDigging == 2) &&
           (DAT_UnitsState.units[iVar5].moveDelay == 0)) {
          if (_lowestMovementSpeed < DAT_UnitsState.units[iVar5].movementSpeed) {
            DAT_UnitsState.units[iVar5].moveDelay =
                 DAT_UnitsState.units[iVar5].unitOrderWhenOnSameTile / 2 + 1;
          }
          else {
            _lowestMovementSpeed = 0;
          }
        }
        iVar3 = iVar3 + 1;
      } while (iVar3 < 2000);
    }
  }
  HoldStrong_lib::__security_check_cookie(_stackCanaries ^ (uint)&_lowestMovementSpeed);
  return;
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

