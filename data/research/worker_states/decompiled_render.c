
// ================= _HoldStrong::UI::Rendering::TextureRenderCore::renderUnitAnimationUnk @ 0044fbf0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::UI::Rendering::TextureRenderCore::renderUnitAnimationUnk
          (TextureRenderCore *this,int xPosition,int yPosition,int width,int height,
          byte *imageAddress)

{
  ushort uVar1;
  byte bVar2;
  uint uVar3;
  int iVar4;
  byte bVar5;
  int iVar6;
  byte *pbVar7;
  byte *pbVar8;
  uint local_24;
  int _heightRangeStart;
  int _heightRangeEnd;
  ushort *_colorPaletteRef;
  
  if (0 < height) {
    if (DAT_RenderedUnitOwner == 1) {
      DAT_RenderedUnitOwner = 4;
    }
    else if (DAT_RenderedUnitOwner == 4) {
      DAT_RenderedUnitOwner = 1;
    }
    if (DAT_TextureRenderCoreObject.mbr_0x10 == 0) {
      _colorPaletteRef =
           (ushort *)
           (DAT_CurrentlyRenderedSpriteID * 0x1458 + 0x1fea604 +
           DAT_BlendingDefinedData.SEC_PlayerSlotUnitColor[DAT_RenderedUnitOwner] * 0x200);
    }
    else {
                    /* indexes into the right gmfileheadercolorpalette and accesses the color data
                        */
      _colorPaletteRef =
           (ushort *)
           (DAT_CurrentlyRenderedSpriteID * 0x1458 + 0x1fea604 + DAT_RenderedUnitOwner * 0x200);
    }
    if (DAT_TextureRenderCoreObject.mbr_0x70 != 0) {
      _colorPaletteRef = (ushort *)DAT_TextureRenderCoreObject.mbr_0x70;
    }
    if (DAT_TextureRenderCoreObject.isZoom2 == 0) {
      if (DAT_TextureRenderCoreObject.drawBufferChoiceValue == RT_SCREEN_MENU) {
        DAT_TextureRenderCoreObject.currentRenderSurface =
             DAT_WindowAndDirectDraw.surfacePointer_screenMenu;
        _heightRangeStart = DAT_TextureRenderCoreObject.screenMenuSurfaceHeightRange.start;
        _heightRangeEnd = DAT_TextureRenderCoreObject.screenMenuSurfaceHeightRange.end;
      }
      else {
        DAT_TextureRenderCoreObject.currentRenderSurface =
             DAT_WindowAndDirectDraw.surfacePointer_mapGame;
        _heightRangeStart = DAT_TextureRenderCoreObject.mapGameSurfaceHeightRange.start;
        _heightRangeEnd = DAT_TextureRenderCoreObject.mapGameSurfaceHeightRange.end;
      }
      if ((yPosition + height <= _heightRangeEnd) ||
         (height = _heightRangeEnd - yPosition, 0 < height)) {
        if (PTR_ARRAY_00c9a490[0] == (undefined *)0x0) {
          PTR_ARRAY_00c9a490[0] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_0;
          PTR_ARRAY_00c9a490[1] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_1;
          PTR_ARRAY_00c9a490[2] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_2;
          PTR_ARRAY_00c9a490[3] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_3;
          PTR_ARRAY_00c9a490[4] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_4;
          PTR_ARRAY_00c9a490[5] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_5;
          PTR_ARRAY_00c9a490[6] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_6;
          PTR_ARRAY_00c9a490[7] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_7;
          PTR_ARRAY_00c9a490[8] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_8;
          PTR_ARRAY_00c9a490[9] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_9;
          PTR_ARRAY_00c9a490[10] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_10;
          PTR_ARRAY_00c9a490[0xb] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_11;
          PTR_ARRAY_00c9a490[0xc] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_12;
          PTR_ARRAY_00c9a490[0xd] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_13;
          PTR_ARRAY_00c9a490[0xe] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_14;
          PTR_ARRAY_00c9a490[0xf] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_15;
          PTR_ARRAY_00c9a490[0x10] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_16;
          PTR_ARRAY_00c9a490[0x11] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_17;
          PTR_ARRAY_00c9a490[0x12] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_18;
          PTR_ARRAY_00c9a490[0x13] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_19;
          PTR_ARRAY_00c9a490[0x14] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_20;
          PTR_ARRAY_00c9a490[0x15] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_21;
          PTR_ARRAY_00c9a490[0x16] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_22;
          PTR_ARRAY_00c9a490[0x17] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_23;
          PTR_ARRAY_00c9a490[0x18] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_24;
          PTR_ARRAY_00c9a490[0x19] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_25;
          PTR_ARRAY_00c9a490[0x1a] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_26;
          PTR_ARRAY_00c9a490[0x1b] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_27;
          PTR_ARRAY_00c9a490[0x1c] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_28;
          PTR_ARRAY_00c9a490[0x1d] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_29;
          PTR_ARRAY_00c9a490[0x1e] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_30;
          PTR_ARRAY_00c9a490[0x1f] = &renderUnitAnimationUnk::override::jmp_0044fe20::case_31;
          PTR_ARRAY_Unknown_UnitGMHeights[0] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_0;
          PTR_ARRAY_Unknown_UnitGMHeights[1] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_1;
          PTR_ARRAY_Unknown_UnitGMHeights[2] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_2;
          PTR_ARRAY_Unknown_UnitGMHeights[3] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_3;
          PTR_ARRAY_Unknown_UnitGMHeights[4] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_4;
          PTR_ARRAY_Unknown_UnitGMHeights[5] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_5;
          PTR_ARRAY_Unknown_UnitGMHeights[6] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_6;
          PTR_ARRAY_Unknown_UnitGMHeights[7] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_7;
          PTR_ARRAY_Unknown_UnitGMHeights[8] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_8;
          PTR_ARRAY_Unknown_UnitGMHeights[9] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_9;
          PTR_ARRAY_Unknown_UnitGMHeights[10] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_10;
          PTR_ARRAY_Unknown_UnitGMHeights[0xb] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_11;
          PTR_ARRAY_Unknown_UnitGMHeights[0xc] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_12;
          PTR_ARRAY_Unknown_UnitGMHeights[0xd] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_13;
          PTR_ARRAY_Unknown_UnitGMHeights[0xe] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_14;
          PTR_ARRAY_Unknown_UnitGMHeights[0xf] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_15;
          PTR_ARRAY_Unknown_UnitGMHeights[0x10] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_16;
          PTR_ARRAY_Unknown_UnitGMHeights[0x11] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_17;
          PTR_ARRAY_Unknown_UnitGMHeights[0x12] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_18;
          PTR_ARRAY_Unknown_UnitGMHeights[0x13] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_19;
          PTR_ARRAY_Unknown_UnitGMHeights[0x14] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_20;
          PTR_ARRAY_Unknown_UnitGMHeights[0x15] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_21;
          PTR_ARRAY_Unknown_UnitGMHeights[0x16] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_22;
          PTR_ARRAY_Unknown_UnitGMHeights[0x17] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_23;
          PTR_ARRAY_Unknown_UnitGMHeights[0x18] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_24;
          PTR_ARRAY_Unknown_UnitGMHeights[0x19] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_25;
          PTR_ARRAY_Unknown_UnitGMHeights[0x1a] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_26;
          PTR_ARRAY_Unknown_UnitGMHeights[0x1b] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_27;
          PTR_ARRAY_Unknown_UnitGMHeights[0x1c] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_28;
          PTR_ARRAY_Unknown_UnitGMHeights[0x1d] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_29;
          PTR_ARRAY_Unknown_UnitGMHeights[0x1e] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_30;
          PTR_ARRAY_Unknown_UnitGMHeights[0x1f] =
               &renderUnitAnimationUnk::override::jmp_0044fe31::case_31;
        }
        if (-1 < xPosition) {
          if (yPosition < _heightRangeStart) {
            _heightRangeStart = _heightRangeStart - yPosition;
            if (height <= _heightRangeStart) {
              return;
            }
            height = height - _heightRangeStart;
            do {
              while( true ) {
                while( true ) {
                  do {
                    pbVar7 = imageAddress;
                    bVar5 = *pbVar7 & 0xe0;
                    imageAddress = pbVar7 + 1;
                  } while (bVar5 == 0x20);
                  if (bVar5 != 0) break;
                  imageAddress = imageAddress + (*pbVar7 & 0xffffff1f) + 1;
                }
                if (bVar5 != 0x40) break;
                imageAddress = pbVar7 + 2;
              }
              _heightRangeStart = _heightRangeStart + -1;
            } while (0 < _heightRangeStart);
          }
          do {
            do {
              bVar5 = *imageAddress;
              bVar2 = *imageAddress & 0xe0;
              imageAddress = imageAddress + 1;
            } while (bVar2 == 0x20);
            if (bVar2 == 0) {
                    /* WARNING: Jumptable at 0x0044fe31 did not pass sanity check. */
                    /* WARNING: Treating indirect jump as call */
              (*(code *)PTR_ARRAY_Unknown_UnitGMHeights[bVar5 & 0xffffff1f])();
              return;
            }
            if (bVar2 == 0x40) {
                    /* WARNING: Jumptable at 0x0044fe20 did not pass sanity check. */
                    /* WARNING: Treating indirect jump as call */
              (*(code *)PTR_ARRAY_00c9a490[bVar5 & 0xffffff1f])();
              return;
            }
            height = height + -1;
          } while (0 < height);
        }
      }
    }
    else {
      DAT_TextureRenderCoreObject.currentRenderSurface =
           DAT_WindowAndDirectDraw.surfacePointer_mapGame;
      if (((yPosition + height <= DAT_TextureRenderCoreObject.mapGameSurfaceHeightRange.end) ||
          (height = DAT_TextureRenderCoreObject.mapGameSurfaceHeightRange.end - yPosition,
          0 < height)) && (-1 < xPosition)) {
        if (yPosition < DAT_TextureRenderCoreObject.mapGameSurfaceHeightRange.start) {
          iVar6 = DAT_TextureRenderCoreObject.mapGameSurfaceHeightRange.start - yPosition;
          if (height <= iVar6) {
            DAT_TextureRenderCoreObject.currentRenderSurface =
                 DAT_WindowAndDirectDraw.surfacePointer_mapGame;
            return;
          }
          height = height - iVar6;
          do {
            while( true ) {
              while( true ) {
                do {
                  pbVar7 = imageAddress;
                  bVar5 = *pbVar7 & 0xe0;
                  imageAddress = pbVar7 + 1;
                } while (bVar5 == 0x20);
                if (bVar5 != 0) break;
                imageAddress = imageAddress + (*pbVar7 & 0xffffff1f) + 1;
              }
              if (bVar5 != 0x40) break;
              imageAddress = pbVar7 + 2;
            }
            iVar6 = iVar6 + -1;
            yPosition = DAT_TextureRenderCoreObject.mapGameSurfaceHeightRange.start;
          } while (0 < iVar6);
        }
        iVar6 = (int)DAT_WindowAndDirectDraw.surfacePointer_mapGame +
                ((uint)yPosition >> 1) * 0x1fb0 + (xPosition & 0xfffffffeU);
        uVar3 = xPosition & 1U;
        do {
          while( true ) {
            while( true ) {
              while( true ) {
                local_24 = uVar3;
                bVar5 = *imageAddress & 0xe0;
                uVar3 = *imageAddress & 0xffffff1f;
                pbVar7 = imageAddress + 1;
                if (bVar5 != 0x20) break;
                imageAddress = pbVar7;
                uVar3 = local_24 + uVar3 + 1;
              }
              if (bVar5 != 0) break;
              iVar4 = uVar3 + 1;
              uVar3 = local_24 + iVar4;
              do {
                if ((local_24 & 1) == 0) {
                  *(ushort *)(iVar6 + local_24) = _colorPaletteRef[*pbVar7];
                }
                pbVar7 = pbVar7 + 1;
                local_24 = local_24 + 1;
                iVar4 = iVar4 + -1;
                imageAddress = pbVar7;
              } while (iVar4 != 0);
            }
            if (bVar5 != 0x40) break;
            uVar1 = _colorPaletteRef[*pbVar7];
            imageAddress = imageAddress + 2;
            iVar4 = uVar3 + 1;
            uVar3 = local_24 + iVar4;
            do {
              if ((local_24 & 1) == 0) {
                *(ushort *)(iVar6 + local_24) = uVar1;
              }
              local_24 = local_24 + 1;
              iVar4 = iVar4 + -1;
            } while (iVar4 != 0);
          }
          iVar6 = iVar6 + 0x1fb0;
          if (height + -1 < 1) {
            return;
          }
          while( true ) {
            while( true ) {
              do {
                pbVar8 = pbVar7;
                bVar5 = *pbVar8 & 0xe0;
                pbVar7 = pbVar8 + 1;
              } while (bVar5 == 0x20);
              if (bVar5 != 0) break;
              pbVar7 = pbVar7 + (*pbVar8 & 0xffffff1f) + 1;
            }
            if (bVar5 != 0x40) break;
            pbVar7 = pbVar8 + 2;
          }
          height = height + -2;
          imageAddress = pbVar7;
          uVar3 = xPosition & 1U;
        } while (0 < height);
      }
    }
  }
  return;
}


// ================= _HoldStrong::Rendering::ViewportRenderState::renderGmOverlayBuilding @ 004e3980 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Rendering::ViewportRenderState::renderGmOverlayBuilding
          (ViewportRenderState *this,int tileIndex,int xUnk,int yUnk,int param_4)

{
  short sVar1;
  BuildingTypeShort BVar2;
  int iVar3;
  int iVar4;
  int iVar5;
  int iVar6;
  int *piVar7;
  uint uVar8;
  int iVar9;
  int iVar10;
  int iVar11;
  GmID GVar12;
  eGM gmID;
  GmID maskGmID;
  int local_18;
  int local_14;
  int local_10;
  int local_8;
  int local_4;
  
  iVar5 = yUnk;
  iVar4 = xUnk;
  DAT_RenderedUnitOwner = DAT_BuildingsState.buildings[tileIndex].playerColorUnk;
  local_18 = 0;
  local_14 = 0;
  if (DAT_BuildingsState.buildings[tileIndex].displayOwnerFlag != 0) {
    sVar1 = DAT_BuildingsState.buildings[tileIndex].tickRelatedVisuallyActiveIndicator;
    if (((sVar1 < 1) || (4 < sVar1)) || (iVar11 = 0x20 - ((int)sVar1 << 5) / 5, iVar11 == 0x20)) {
      iVar11 = 0;
    }
    BVar2 = DAT_BuildingsState.buildings[tileIndex].buildingType;
    if (BVar2 == BT_CAMPGROUND) {
      if (DAT_BuildingsState.buildings[tileIndex].owner ==
          DAT_GameSynchronyState.currentPlayerSlotID) {
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        UI::Rendering::TextureRenderCore::renderGMWithAlphaMask
                  (&DAT_TextureRenderCoreObject,GID_FLOAT_POP_CIRC,iVar11,
                   (xUnk - DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray[0x55].originX)
                   + -5,(yUnk - DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray[0x55].
                                originY) + -0x59,GID_FLOAT_POP_CIRC,iVar11 + 0x65,0);
      }
    }
    else {
      iVar6 = 0;
      if (DAT_TileMapState.field93_0x5548c8 != 0) {
        return;
      }
      switch(BVar2) {
      case BT_WOODCUTTERSHUT:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = 0xbd;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,iVar11,xUnk + -0x27,
                     yUnk + -0x67);
        }
        DAT_GmImageAddressToBeRendered = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        DAT_RenderedUnitOwner = 0;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_WOODCUTTER;
        if (DAT_GmImageAddressToBeRendered != 0) {
          UI::Rendering::TextureRenderCore::renderUnitAnimationUnk
                    (&DAT_TextureRenderCoreObject,xUnk + -0x23,yUnk + -0x39,
                     (int)DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].width,
                     (int)DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].height,
                     (byte *)(DAT_GMImageOffsets[DAT_GmImageAddressToBeRendered] +
                             (int)DAT_TextureRenderCoreObject.gmProcessedImageData));
        }
        DAT_GmImageAddressToBeRendered = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        if (DAT_GmImageAddressToBeRendered != 0) {
          UI::Rendering::TextureRenderCore::renderUnitAnimationUnk
                    (&DAT_TextureRenderCoreObject,xUnk + -0x38,yUnk + -0x46,
                     (int)DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].width,
                     (int)DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].height,
                     (byte *)(DAT_GMImageOffsets[DAT_GmImageAddressToBeRendered] +
                             (int)DAT_TextureRenderCoreObject.gmProcessedImageData));
        }
        break;
      case BT_IRONMINE:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = 0xbd;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,iVar11,xUnk + -0x27,
                     yUnk + -0x21);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        DAT_RenderedUnitOwner = 0;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_IRON_MINER;
        if (iVar11 != 0) {
          sVar1 = DAT_BuildingsState.buildings[tileIndex].field117_0x11a;
          if (sVar1 == 0) {
            local_18 = -0x1f;
            local_14 = -0x58;
          }
          else if ((sVar1 == 1) || (sVar1 == 2)) {
            local_14 = -0x9d;
            local_18 = -0x1a;
          }
          if (sVar1 == 0) {
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_MINE_ANIMS,iVar11,local_18 + xUnk,
                       local_14 + yUnk);
          }
          else {
            UI::Rendering::TextureRenderCore::renderGMWithBlending
                      (&DAT_TextureRenderCoreObject,GID_ANIM_IRON_MINER,iVar11,local_18 + xUnk,
                       local_14 + yUnk,(uint)DAT_BuildingsState.buildings[tileIndex].field235_0x292)
            ;
          }
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field23_0x44;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_MINE_ANIMS,iVar11,xUnk + -0x1f,yUnk + -0x59);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field29_0x5c;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_MINE_ANIMS,iVar11,xUnk + -0x17,yUnk + -0x36);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        if (iVar11 != 0) {
          sVar1 = DAT_BuildingsState.buildings[tileIndex].state;
          if (sVar1 == 0) {
            iVar6 = -0x23;
LAB_004e3f6e:
            iVar9 = -0x46;
          }
          else if (sVar1 == 1) {
            iVar6 = -0x23;
            iVar9 = -0x38;
          }
          else {
            if (sVar1 == 2) {
              iVar6 = -0x23;
              goto LAB_004e3f6e;
            }
            if (sVar1 == 3) {
              iVar6 = -0x23;
              iVar9 = -0x4e;
            }
            else if (sVar1 == 4) {
              iVar6 = -0x23;
              iVar9 = -0x59;
            }
            else {
              if (sVar1 != 5) {
                iVar6 = -0x33;
                goto LAB_004e3f6e;
              }
              iVar6 = -0x23;
              iVar9 = -0x59;
            }
          }
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_MINE_ANIMS,iVar11,iVar6 + xUnk,iVar9 + yUnk);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x54;
          iVar9 = xUnk + -0x33;
          gmID = GM_MINE_ANIMS;
_HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething:
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,gmID,iVar11,iVar9,iVar6);
        }
        break;
      case BT_PITCHRIG:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x50;
          iVar9 = xUnk + 0xc;
LAB_004e55da:
          DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
          gmID = GM_ANIM_FLAG_SMALL;
          goto _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething
          ;
        }
        break;
      case BT_HUNTERSHUT:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = 0xbd;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,iVar11,xUnk + -0x25,
                     yUnk + -0x56);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        DAT_RenderedUnitOwner = 0;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_HUNTER;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x3c;
          iVar9 = xUnk + -0x23;
          gmID = GM_HUNTER_ANIMS;
          goto _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething
          ;
        }
        break;
      case BT_MERCENARYPOST:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x6b;
LAB_004e55d5:
          iVar9 = xUnk + -0x25;
          goto LAB_004e55da;
        }
        break;
      case BT_BARRACKS:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x75;
          goto LAB_004e55d5;
        }
        break;
      case BT_ARMORY:
        piVar7 = &DAT_BuildingsState.buildings[tileIndex].tileRef2;
        do {
          if (piVar7[-1] == param_4) break;
          if (*piVar7 == param_4) {
            iVar6 = iVar6 + 1;
            break;
          }
          if (piVar7[1] == param_4) {
            iVar6 = iVar6 + 2;
            break;
          }
          if (piVar7[2] == param_4) {
            iVar6 = iVar6 + 3;
            break;
          }
          iVar6 = iVar6 + 4;
          piVar7 = piVar7 + 4;
        } while (iVar6 < 0x10);
        iVar9 = 0;
        local_10 = 0;
        local_18 = 0;
        local_14 = 0;
        local_4 = 0;
        switch(DAT_TileMapState.mapOrientation) {
        case 0:
          iVar9 = 5;
          local_4 = 0;
          local_10 = 7;
          local_18 = 0xd;
          local_14 = 0xf;
          break;
        case 2:
          iVar9 = 4;
          local_4 = 3;
          local_10 = 6;
          local_18 = 0xc;
          local_14 = 0xe;
          break;
        case 4:
          iVar9 = 0;
          local_4 = 0xf;
          local_10 = 2;
          local_18 = 8;
          local_14 = 10;
          break;
        case 6:
          local_4 = 0xc;
          iVar9 = 1;
          local_10 = 3;
          local_18 = 9;
          local_14 = 0xb;
        }
        if (iVar6 == iVar9) {
          iVar10 = DAT_BuildingsState.buildings[tileIndex].field29_0x5c;
LAB_004e4d8a:
          if (iVar10 < 0x20) goto LAB_004e4d8f;
          iVar10 = 0;
          GVar12 = GID_ANIM_GOODS;
          local_8 = 0;
        }
        else {
          if (iVar6 == local_10) {
            iVar10 = DAT_BuildingsState.buildings[tileIndex].shouldRenderSomeOverlay;
            goto LAB_004e4d8a;
          }
          if (iVar6 == local_18) {
            iVar10 = DAT_BuildingsState.buildings[tileIndex].field37_0x7c;
            goto LAB_004e4d8a;
          }
          if (iVar6 == local_14) {
            iVar10 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
            goto LAB_004e4d8a;
          }
LAB_004e4d8f:
          GVar12 = GID_ANIM_SHIELDS;
          local_8 = -10;
          iVar10 = DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray[0x68].originY;
        }
        iVar3 = DAT_BuildingsState.buildings[tileIndex].field29_0x5c;
        DAT_RenderedUnitOwner = 0;
        DAT_CurrentlyRenderedSpriteID = GVar12;
        if ((iVar3 != 0) && (iVar6 == iVar9)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GVar12,
                     DAT_BuildingsState.buildings[tileIndex].field29_0x5c,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [iVar3 + GMTotalPicturesProcessed[GVar12] + -1].width / 2) + 0xf +
                     local_8,(yUnk - DAT_GMImageHeaders.imh
                                     [iVar3 + GMTotalPicturesProcessed[GVar12] + -1].height) + -0xf
                             + iVar10,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].shouldRenderSomeOverlay;
        if ((iVar9 != 0) && (iVar6 == local_10)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GVar12,
                     DAT_BuildingsState.buildings[tileIndex].shouldRenderSomeOverlay,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [iVar9 + GMTotalPicturesProcessed[GVar12] + -1].width / 2) + 0xf +
                     local_8,(yUnk - DAT_GMImageHeaders.imh
                                     [iVar9 + GMTotalPicturesProcessed[GVar12] + -1].height) + -0xf
                             + iVar10,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field37_0x7c;
        if ((iVar9 != 0) && (iVar6 == local_18)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GVar12,
                     DAT_BuildingsState.buildings[tileIndex].field37_0x7c,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [iVar9 + GMTotalPicturesProcessed[GVar12] + -1].width / 2) + 0xf +
                     local_8,(yUnk - DAT_GMImageHeaders.imh
                                     [iVar9 + GMTotalPicturesProcessed[GVar12] + -1].height) + -0xf
                             + iVar10,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        if ((iVar9 != 0) && (iVar6 == local_14)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GVar12,iVar9,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [iVar9 + GMTotalPicturesProcessed[GVar12] + -1].width / 2) + 0xf +
                     local_8,(yUnk - DAT_GMImageHeaders.imh
                                     [iVar9 + GMTotalPicturesProcessed[GVar12] + -1].height) + -0xf
                             + iVar10,iVar11);
        }
        if (param_4 == *(int *)(DAT_BuildingsState.buildings[tileIndex].workers + local_4 * 2 + 8))
        {
          DAT_RenderedUnitOwner = DAT_BuildingsState.buildings[tileIndex].playerColorUnk;
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field36_0x78;
          DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
          if (iVar11 != 0) {
            iVar6 = yUnk + -0x88;
            iVar9 = xUnk + -0x26;
            goto LAB_004e55da;
          }
        }
        break;
      case BT_FLETCHER:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x82;
          goto LAB_004e55d5;
        }
        break;
      case BT_BLACKSMITH:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = 0xbd;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,iVar11,xUnk + -0x25,
                     yUnk + -0x7b);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        DAT_RenderedUnitOwner = 2;
        DAT_CurrentlyRenderedSpriteID = 0x3a;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_WORKSHOP_SMITH_ANIMS,iVar11,xUnk + -0x23,
                     yUnk + -0x49);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        DAT_RenderedUnitOwner = 0;
        DAT_CurrentlyRenderedSpriteID = GID_SMOKE_30X30;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_SMOKE_30X30,iVar11,xUnk + 3,yUnk + -0x7c,0x10)
          ;
        }
        break;
      case BT_POLETURNER:
      case BT_TANNER:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x80;
          goto LAB_004e55d5;
        }
        break;
      case BT_ARMOURER:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x89;
          goto LAB_004e55d5;
        }
        break;
      case BT_BAKERY:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = 0xbd;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,iVar11,xUnk + -0x25,
                     yUnk + -0x7b);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        DAT_RenderedUnitOwner = 0;
        DAT_CurrentlyRenderedSpriteID = 0x42;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_WORKSHOP_BAKER_ANIMS,iVar11,xUnk + -0x14,
                     yUnk + -0x5f);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        DAT_RenderedUnitOwner = 0;
        DAT_CurrentlyRenderedSpriteID = GID_SMOKE_30X30;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_SMOKE_30X30,iVar11,xUnk + -4,yUnk + -0x8c,0x10
                    );
        }
        break;
      case BT_BREWERY:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = 0xbd;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,iVar11,xUnk + -0x25,
                     yUnk + -0x7b);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        DAT_RenderedUnitOwner = 2;
        DAT_CurrentlyRenderedSpriteID = 0x33;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_WORKSHOP_BREW_ANIMS,iVar11,xUnk + -0x3c,
                     yUnk + -0x44);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        DAT_RenderedUnitOwner = 0;
        DAT_CurrentlyRenderedSpriteID = GID_SMOKE_30X30;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_SMOKE_30X30,iVar11,xUnk + 7,yUnk + -0x7c,0x10)
          ;
        }
        break;
      case BT_GRANARY:
        iVar6 = 0;
        piVar7 = &DAT_BuildingsState.buildings[tileIndex].tileRef2;
        do {
          if (piVar7[-1] == param_4) break;
          if (*piVar7 == param_4) {
            iVar6 = iVar6 + 1;
            break;
          }
          if (piVar7[1] == param_4) {
            iVar6 = iVar6 + 2;
            break;
          }
          if (piVar7[2] == param_4) {
            iVar6 = iVar6 + 3;
            break;
          }
          iVar6 = iVar6 + 4;
          piVar7 = piVar7 + 4;
        } while (iVar6 < 0x10);
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        if ((iVar9 != 0) && (iVar6 == 0)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].field20_0x38,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
        if ((iVar9 != 0) && (iVar6 == 1)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].field22_0x40,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].shouldRenderRoof;
        if ((iVar9 != 0) && (iVar6 == 2)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].shouldRenderRoof,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field34_0x70;
        if ((iVar9 != 0) && (iVar6 == 3)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].field34_0x70,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        if ((iVar9 != 0) && (iVar6 == 4)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].field21_0x3c,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field23_0x44;
        if ((iVar9 != 0) && (iVar6 == 5)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].field23_0x44,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field32_0x68;
        if ((iVar9 != 0) && (iVar6 == 6)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].field32_0x68,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field37_0x7c;
        if ((iVar9 != 0) && (iVar6 == 7)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].field37_0x7c,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field29_0x5c;
        if ((iVar9 != 0) && (iVar6 == 8)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].field29_0x5c,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].shouldRenderSomeOverlay;
        if ((iVar9 != 0) && (iVar6 == 9)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].shouldRenderSomeOverlay,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field35_0x74;
        if ((iVar9 != 0) && (iVar6 == 10)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].field35_0x74,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        if ((iVar9 != 0) && (iVar6 == 0xb)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].field39_0x84,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field33_0x6c;
        if ((iVar9 != 0) && (iVar6 == 0xc)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].field33_0x6c,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field36_0x78;
        if ((iVar9 != 0) && (iVar6 == 0xd)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].field36_0x78,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].ownerFlagFrame;
        if ((iVar9 != 0) && (iVar6 == 0xe)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,
                     DAT_BuildingsState.buildings[tileIndex].ownerFlagFrame,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        iVar9 = DAT_BuildingsState.buildings[tileIndex].field40_0x88;
        if ((iVar9 != 0) && (iVar6 == 0xf)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_GOODS,iVar9,
                     (xUnk - (int)DAT_GMImageHeaders.imh
                                  [GMTotalPicturesProcessed[0x1c] + iVar9 + -1].width / 2) + 0xf,
                     (yUnk - DAT_GMImageHeaders.imh[GMTotalPicturesProcessed[0x1c] + iVar9 + -1].
                             height) + -5,iVar11);
        }
        break;
      case BT_QUARRY:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = 0xbd;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,iVar11,xUnk + -0x26,
                     yUnk + -0x3c);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        DAT_RenderedUnitOwner = 1;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_QUARRY;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_QUARRY_ANIMS,iVar11,xUnk + 0xc,yUnk + -0x8c);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_QUARRY_ANIMS,iVar11,xUnk + -0x31,yUnk + -0x88);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_QUARRY_ANIMS,iVar11,xUnk + -0x20,yUnk + -0x6b);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field23_0x44;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x6f;
          iVar9 = xUnk + -0x5f;
          gmID = GM_QUARRY_ANIMS;
          goto _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething
          ;
        }
        break;
      case BT_INN:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = 0xbd;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,iVar11,xUnk + -0x45,
                     yUnk + -0x95);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_INN;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_INN,iVar11,
                     DAT_BuildingsState.buildings[tileIndex].spriteOffetX + xUnk,
                     DAT_BuildingsState.buildings[tileIndex].spriteOffetY + yUnk);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_INN,iVar11,
                     DAT_BuildingsState.buildings[tileIndex].spriteOffetX + xUnk,
                     DAT_BuildingsState.buildings[tileIndex].spriteOffetY + yUnk);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_INN,iVar11,
                     DAT_BuildingsState.buildings[tileIndex].spriteOffetX + xUnk,
                     DAT_BuildingsState.buildings[tileIndex].spriteOffetY + yUnk);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field23_0x44;
        if (iVar11 != 0) {
          iVar6 = DAT_BuildingsState.buildings[tileIndex].spriteOffetY + yUnk;
          iVar9 = DAT_BuildingsState.buildings[tileIndex].spriteOffetX + xUnk;
          gmID = GM_ANIM_INN;
          goto _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething
          ;
        }
        break;
      case BT_APOTHECARY:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0xb1;
          iVar9 = xUnk + 5;
          goto LAB_004e55da;
        }
        break;
      case BT_ENGINEERSGUILD:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x72;
          iVar9 = xUnk + -0x33;
          goto LAB_004e55da;
        }
        break;
      case BT_TUNNELERSGUILD:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x77;
          iVar9 = xUnk + -0x36;
          goto LAB_004e55da;
        }
        break;
      case BT_MARKETPLACE:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x6a;
          iVar9 = xUnk + -0x27;
          goto LAB_004e55da;
        }
        break;
      case BT_OILSMELTER:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = 0xbd;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,iVar11,xUnk + 3,yUnk + -0x7d);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        DAT_RenderedUnitOwner = 0;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_BOILED_OIL;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_OIL_ANIMS,iVar11,xUnk + -0x23,yUnk + -0x3e);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        if (iVar11 != 0) {
          iVar9 = xUnk + -0x23;
          if (iVar11 < 0x7b) {
            iVar6 = yUnk + -100;
            gmID = GM_OIL_ANIMS;
          }
          else {
            iVar6 = yUnk + -0x66;
            gmID = GM_OIL_ANIMS;
          }
          goto _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething
          ;
        }
        break;
      case BT_WHEATFARM:
      case BT_HOPFARM:
      case BT_APPLEFARM:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x6d;
          iVar9 = xUnk + -0x37;
          goto LAB_004e55da;
        }
        break;
      case BT_DAIRYFARM:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = 0xbd;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,iVar11,xUnk + -0x37,
                     yUnk + -0x6d);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        DAT_RenderedUnitOwner = 0;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FARMER;
        if (iVar11 != 0) {
          sVar1 = DAT_BuildingsState.buildings[tileIndex].field66_0xbe;
          if (sVar1 == 0) {
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_FARMER_ANIMS,iVar11,xUnk + -0x23,yUnk + -0x51
                      );
          }
          else {
            UI::Rendering::TextureRenderCore::renderGMWithBlending
                      (&DAT_TextureRenderCoreObject,GID_ANIM_FARMER,iVar11,xUnk + -0x23,yUnk + -0x51
                       ,(int)sVar1);
          }
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        if (iVar11 != 0) {
          sVar1 = DAT_BuildingsState.buildings[tileIndex].field66_0xbe;
          if (sVar1 == 0) {
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_FARMER_ANIMS,iVar11,xUnk + -0x23,yUnk + -0x51
                      );
          }
          else {
            UI::Rendering::TextureRenderCore::renderGMWithBlending
                      (&DAT_TextureRenderCoreObject,GID_ANIM_FARMER,iVar11,xUnk + -0x23,yUnk + -0x51
                       ,(int)sVar1);
          }
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_FARMER_ANIMS,iVar11,xUnk + -0x23,yUnk + -0x51);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field23_0x44;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x51;
          iVar9 = xUnk + -0x23;
          gmID = GM_FARMER_ANIMS;
          goto _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething
          ;
        }
        break;
      case BT_MILL:
        iVar6 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = 0xbd;
        if (iVar6 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,iVar6,xUnk + -0x26,yUnk + -0x72
                    );
        }
        iVar6 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        DAT_RenderedUnitOwner = 0;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_WINDMILL;
        if (iVar6 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_WINDMILL_ANIMS,iVar6,xUnk + -0x4e,yUnk + -0x103
                    );
        }
        iVar6 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        if (iVar6 != 0) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_ANIM_WINDMILL,iVar6,xUnk + -0x4e,yUnk + -0x103
                     ,iVar11);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_WINDMILL_ANIMS,iVar11,xUnk + -0x4e,yUnk + -0xd0
                    );
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field23_0x44;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x124;
          iVar9 = xUnk + -0x59;
          gmID = GM_WINDMILL_ANIMS;
          goto _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething
          ;
        }
        break;
      case BT_STABLES:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = 0xbd;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,iVar11,xUnk + -0x12,yUnk + -99)
          ;
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field23_0x44;
        DAT_RenderedUnitOwner = 0;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_STABLES;
        if (iVar11 != 0) {
          sVar1 = DAT_BuildingsState.buildings[tileIndex].field66_0xbe;
          if (iVar11 < 0x26) {
            if (sVar1 == 0) {
              iVar6 = yUnk + -0x6b;
              iVar9 = xUnk + -0x50;
LAB_004e44fe:
              UI::Rendering::TextureRenderCore::renderGM
                        (&DAT_TextureRenderCoreObject,GM_STABLE_ANIMS,iVar11,iVar9,iVar6);
            }
            else {
              UI::Rendering::TextureRenderCore::renderGMWithBlending
                        (&DAT_TextureRenderCoreObject,GID_ANIM_STABLES,iVar11,xUnk + -0x50,
                         yUnk + -0x6b,(int)sVar1);
            }
          }
          else {
            if (sVar1 == 0) {
              iVar6 = yUnk + -100;
              iVar9 = xUnk + -0x67;
              goto LAB_004e44fe;
            }
            UI::Rendering::TextureRenderCore::renderGMWithBlending
                      (&DAT_TextureRenderCoreObject,GID_ANIM_STABLES,iVar11,xUnk + -0x50,
                       yUnk + -0x6b,(int)sVar1);
          }
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
        if (iVar11 != 0) {
          sVar1 = DAT_BuildingsState.buildings[tileIndex].field66_0xbe;
          if (iVar11 < 0x26) {
            if (sVar1 == 0) {
              iVar6 = yUnk + -0x60;
              iVar9 = xUnk + -0x3a;
LAB_004e4573:
              UI::Rendering::TextureRenderCore::renderGM
                        (&DAT_TextureRenderCoreObject,GM_STABLE_ANIMS,iVar11,iVar9,iVar6);
            }
            else {
              UI::Rendering::TextureRenderCore::renderGMWithBlending
                        (&DAT_TextureRenderCoreObject,GID_ANIM_STABLES,iVar11,xUnk + -0x3a,
                         yUnk + -0x60,(int)sVar1);
            }
          }
          else {
            if (sVar1 == 0) {
              iVar6 = yUnk + -0x53;
              iVar9 = xUnk + -0x51;
              goto LAB_004e4573;
            }
            UI::Rendering::TextureRenderCore::renderGMWithBlending
                      (&DAT_TextureRenderCoreObject,GID_ANIM_STABLES,iVar11,xUnk + -0x3a,
                       yUnk + -0x60,(int)sVar1);
          }
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        if (iVar11 != 0) {
          sVar1 = DAT_BuildingsState.buildings[tileIndex].field66_0xbe;
          if (iVar11 < 0x26) {
            if (sVar1 == 0) {
              iVar6 = yUnk + -0x55;
              iVar9 = xUnk + -0x24;
LAB_004e45e8:
              UI::Rendering::TextureRenderCore::renderGM
                        (&DAT_TextureRenderCoreObject,GM_STABLE_ANIMS,iVar11,iVar9,iVar6);
            }
            else {
              UI::Rendering::TextureRenderCore::renderGMWithBlending
                        (&DAT_TextureRenderCoreObject,GID_ANIM_STABLES,iVar11,xUnk + -0x24,
                         yUnk + -0x55,(int)sVar1);
            }
          }
          else {
            if (sVar1 == 0) {
              iVar6 = yUnk + -0x4a;
              iVar9 = xUnk + -0x37;
              goto LAB_004e45e8;
            }
            UI::Rendering::TextureRenderCore::renderGMWithBlending
                      (&DAT_TextureRenderCoreObject,GID_ANIM_STABLES,iVar11,xUnk + -0x24,
                       yUnk + -0x55,(int)sVar1);
          }
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        if (iVar11 != 0) {
          sVar1 = DAT_BuildingsState.buildings[tileIndex].field66_0xbe;
          if (iVar11 < 0x26) {
            if (sVar1 == 0) {
              UI::Rendering::TextureRenderCore::renderGM
                        (&DAT_TextureRenderCoreObject,GM_STABLE_ANIMS,iVar11,xUnk + -0xe,
                         yUnk + -0x4a);
            }
            else {
              UI::Rendering::TextureRenderCore::renderGMWithBlending
                        (&DAT_TextureRenderCoreObject,GID_ANIM_STABLES,iVar11,xUnk + -0xe,
                         yUnk + -0x4a,(int)sVar1);
            }
            sVar1 = DAT_BuildingsState.buildings[tileIndex].field66_0xbe;
            if (sVar1 == 0) {
              iVar6 = yUnk + -0x49;
              iVar9 = xUnk + -2;
              iVar11 = 0x26;
              gmID = GM_STABLE_ANIMS;
              goto 
              _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething;
            }
            UI::Rendering::TextureRenderCore::renderGMWithBlending
                      (&DAT_TextureRenderCoreObject,GID_ANIM_STABLES,0x26,xUnk + -0xd,yUnk + -0x49,
                       (int)sVar1);
          }
          else {
            if (sVar1 == 0) {
              iVar6 = yUnk + -0x3f;
              iVar9 = xUnk + -0x21;
              gmID = GM_STABLE_ANIMS;
              goto 
              _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething;
            }
            UI::Rendering::TextureRenderCore::renderGMWithBlending
                      (&DAT_TextureRenderCoreObject,GID_ANIM_STABLES,iVar11,xUnk + -0xe,yUnk + -0x4a
                       ,(int)sVar1);
          }
        }
        break;
      case BT_CHAPEL:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x7c;
          iVar9 = xUnk + -0x26;
          goto LAB_004e55da;
        }
        break;
      case BT_CHURCH:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x97;
          iVar9 = xUnk + -9;
          goto LAB_004e55da;
        }
        break;
      case BT_CATHEDRAL:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field39_0x84;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0xca;
          iVar9 = xUnk + -0xd;
          goto LAB_004e55da;
        }
        break;
      case BT_STONEKEEP:
        if ((DAT_BuildingsState.buildings[tileIndex].field62_0xb0 == 0) &&
           (iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38, iVar11 != 0)) {
          iVar6 = yUnk + -0x8f;
          iVar9 = xUnk + -0x60;
          gmID = GM_CASTLE_ANIMS;
          goto _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething
          ;
        }
        break;
      case BT_STRONGHOLD:
        if ((DAT_BuildingsState.buildings[tileIndex].field62_0xb0 == 0) &&
           (iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38, iVar11 != 0)) {
          iVar6 = yUnk + -0x12a;
          iVar9 = xUnk + -0x9f;
          gmID = GM_CASTLE_ANIMS;
          goto _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething
          ;
        }
        break;
      case BT_GATEHOUSELARGE:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -7,yUnk + -0xc1);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x60,yUnk + -0xc1);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + 3,yUnk + -0x5b);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field23_0x44;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x33,yUnk + -0x5b);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field29_0x5c;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_BODY_GATE,iVar11,xUnk + 0x11,yUnk + -0x5e);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].shouldRenderRoof;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x5e;
          iVar9 = xUnk + -0x56;
          gmID = GM_BODY_GATE;
          goto _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething
          ;
        }
        break;
      case BT_GATEHOUSESMALL:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + 5,yUnk + -0xb2);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x40,yUnk + -0xb1);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0xd,yUnk + -0x53);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field23_0x44;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x23,yUnk + -0x53);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field29_0x5c;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_BODY_GATE,iVar11,xUnk,yUnk + -0x58);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].shouldRenderRoof;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x58;
          iVar9 = xUnk + -0x46;
          gmID = GM_BODY_GATE;
          goto _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething
          ;
        }
        break;
      case BT_WOODGATE1:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + 3,yUnk + -0x6e);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field21_0x3c;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x20,yUnk + -0x6a);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x20,yUnk + -0x46);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field23_0x44;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + 8,yUnk + -0x47);
        }
        if (DAT_BuildingsState.buildings[tileIndex].field62_0xb0 == 0) {
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field29_0x5c;
          if (iVar11 != 0) {
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + 0x11,yUnk + -0x37)
            ;
          }
          iVar11 = DAT_BuildingsState.buildings[tileIndex].shouldRenderRoof;
          if (iVar11 != 0) {
            iVar6 = yUnk + -0x37;
            iVar9 = xUnk + -0x15;
            gmID = GM_CASTLE_ANIMS;
            goto 
            _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething;
          }
        }
        break;
      case BT_DRAWBRIDGE:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        if (iVar11 != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + 7,yUnk + -0x7c);
        }
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field23_0x44;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x7e;
          iVar9 = xUnk + -0x33;
          gmID = GM_CASTLE_ANIMS;
          goto _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething
          ;
        }
        break;
      case BT_TOWER1:
        if (DAT_BuildingsState.buildings[tileIndex].field62_0xb0 == 0) {
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
          if (iVar11 != 0) {
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x21,
                       yUnk + -0x140);
          }
          iVar11 = DAT_BuildingsState.buildings[tileIndex].shouldRenderRoof;
          if (iVar11 != 0) {
            iVar6 = yUnk + -0x17b;
            iVar9 = xUnk + -0x22;
            gmID = GM_CASTLE_ANIMS;
            goto 
            _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething;
          }
        }
        break;
      case BT_TOWER2:
        if (DAT_BuildingsState.buildings[tileIndex].field62_0xb0 == 0) {
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
          if (iVar11 != 0) {
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x30,yUnk + -0xc2
                      );
          }
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
          if (iVar11 != 0) {
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x29,yUnk + -0x93
                      );
          }
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field29_0x5c;
          if (iVar11 != 0) {
            iVar6 = yUnk + -0x8c;
            iVar9 = xUnk + -2;
            gmID = GM_CASTLE_ANIMS;
            goto 
            _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething;
          }
        }
        break;
      case BT_TOWER3:
        if (DAT_BuildingsState.buildings[tileIndex].field62_0xb0 == 0) {
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
          if (iVar11 != 0) {
                    /* crenellations  */
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x3f,yUnk + -0xe1
                      );
          }
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
          if (iVar11 != 0) {
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x29,yUnk + -0x96
                      );
          }
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field29_0x5c;
          if (iVar11 != 0) {
            iVar6 = yUnk + -0x93;
            iVar9 = xUnk + 0xd;
            gmID = GM_CASTLE_ANIMS;
            goto 
            _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething;
          }
        }
        break;
      case BT_TOWER4:
        if (DAT_BuildingsState.buildings[tileIndex].field62_0xb0 == 0) {
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
          if (iVar11 != 0) {
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x4d,yUnk + -0xf6
                      );
          }
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
          if (iVar11 != 0) {
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x39,yUnk + -0x9a
                      );
          }
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field29_0x5c;
          if (iVar11 != 0) {
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + 0xf,yUnk + -0x96);
          }
          iVar11 = DAT_BuildingsState.buildings[tileIndex].shouldRenderRoof;
          if (iVar11 != 0) {
                    /* roof */
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x4d,
                       yUnk + -0x13b);
          }
          iVar11 = DAT_BuildingsState.buildings[tileIndex].shouldRenderSomeOverlay;
          if (iVar11 != 0) {
            iVar6 = yUnk + -0x114;
            iVar9 = xUnk + -0x4d;
            gmID = GM_CASTLE_ANIMS;
            goto 
            _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething;
          }
        }
        break;
      case BT_TOWER5:
        if (DAT_BuildingsState.buildings[tileIndex].field62_0xb0 == 0) {
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
          if (iVar11 != 0) {
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x4c,
                       yUnk + -0x104);
          }
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field22_0x40;
          if (iVar11 != 0) {
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,iVar11,xUnk + -0x32,yUnk + -0x9d
                      );
          }
          iVar11 = DAT_BuildingsState.buildings[tileIndex].field29_0x5c;
          if (iVar11 != 0) {
            iVar6 = yUnk + -0x97;
            iVar9 = xUnk + 0x10;
            gmID = GM_CASTLE_ANIMS;
            goto 
            _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething;
          }
        }
        break;
      case BT_CHOPPINGBLOCK:
        iVar11 = DAT_BuildingsState.buildings[tileIndex].field20_0x38;
        DAT_CurrentlyRenderedSpriteID = GID_ANIM_CHOPPING_BLOCK;
        DAT_RenderedUnitOwner = 0;
        if (iVar11 != 0) {
          iVar6 = yUnk + -0x4c;
          iVar9 = xUnk + -0x23;
          gmID = GM_ANIM_CHOPPING_BLOCK;
          goto _HoldStrong_Rendering_ViewportRenderState_renderGmOverlayBuilding_LAB_renderSomething
          ;
        }
      }
    }
  }
  iVar11 = DAT_BuildingDefinedData.DAT_BuildingHeights
           [(short)DAT_BuildingsState.buildings[tileIndex].buildingType];
  xUnk = 0;
  yUnk = 0;
  if (iVar11 == 0) {
    uVar8 = DAT_BuildingsState.buildings[tileIndex].widthOrHeight;
    xUnk = uVar8 << 5;
    yUnk = uVar8 << 4;
  }
  if (((((DAT_GameCore.currentMenuViewType == MVT_BUILDING_AND_STATUS_MENU) &&
        (tileIndex == DAT_BuildingsState.menuSelectedBuildingID)) ||
       ((tileIndex == DAT_BuildingsState.field28_0x18e05c &&
        (DAT_BuildingsState.field29_0x18e060 == DAT_BuildingsState.buildings[tileIndex].uid)))) &&
      (((((sVar1 = DAT_BuildingsState.buildings[tileIndex].maxHealth, sVar1 != 0 &&
          (DAT_BuildingsState.buildings[tileIndex].buildingType != BT_MANORHOUSE)) &&
         (DAT_BuildingsState.buildings[tileIndex].buildingType != BT_STONEKEEP)) &&
        ((DAT_BuildingsState.buildings[tileIndex].buildingType != BT_STRONGHOLD &&
         (DAT_BuildingsState.buildings[tileIndex].buildingType != BT_KEEPFOUR)))) &&
       (DAT_BuildingsState.buildings[tileIndex].buildingType != BT_KEEPFIVE)))) &&
     (DAT_BuildingsState.buildings[tileIndex].buildingType != BT_CAMPGROUND)) {
    iVar6 = Map::Navigation::DirectionAlgorithmState::computeHealthPercentage
                      (&DAT_DirectionAlgorithmState,
                       (int)DAT_BuildingsState.buildings[tileIndex].currentHealth,(int)sVar1);
    switch(DAT_BuildingsState.buildings[tileIndex].buildingType) {
    case BT_GATEHOUSELARGE:
      yUnk = yUnk + 0x14;
      break;
    case BT_GATEHOUSESMALL:
      yUnk = yUnk + 0x1e;
      break;
    case BT_SIEGETOWER_PLACED:
      yUnk = yUnk + -0x1e;
      break;
    case BT_TOWER2:
      yUnk = yUnk + 0x50;
      break;
    case BT_TOWER3:
    case BT_TOWER4:
      yUnk = yUnk + 0x5a;
      break;
    case BT_TOWER5:
      yUnk = yUnk + 100;
    }
    if ((uint)(iVar6 / 10) < 0xb) {
      BVar2 = DAT_BuildingsState.buildings[tileIndex].buildingType;
      if ((BVar2 == BT_GRANARY) || (BVar2 == BT_ARMORY)) {
        iVar9 = 0;
        piVar7 = &DAT_BuildingsState.buildings[tileIndex].tileRef2;
        do {
          if (piVar7[-1] == param_4) break;
          if (*piVar7 == param_4) {
            iVar9 = iVar9 + 1;
            break;
          }
          if (piVar7[1] == param_4) {
            iVar9 = iVar9 + 2;
            break;
          }
          if (piVar7[2] == param_4) {
            iVar9 = iVar9 + 3;
            break;
          }
          iVar9 = iVar9 + 4;
          piVar7 = piVar7 + 4;
        } while (iVar9 < 0x10);
        if (DAT_TileMapState.mapOrientation == 0) {
          if (iVar9 == 0xf) goto LAB_004e57de;
        }
        else if (DAT_TileMapState.mapOrientation == 2) {
          if (iVar9 == 0xc) goto LAB_004e57de;
        }
        else if (DAT_TileMapState.mapOrientation == 4) {
          if (iVar9 == 0) {
LAB_004e57de:
            iVar11 = (iVar5 - iVar11) - yUnk;
            goto LAB_004e57f0;
          }
        }
        else if ((DAT_TileMapState.mapOrientation == 6) && (iVar9 == 3)) goto LAB_004e57de;
      }
      else {
        iVar11 = (iVar5 - iVar11) - yUnk;
LAB_004e57f0:
        UI::Rendering::TextureRenderCore::renderGM
                  (&DAT_TextureRenderCoreObject,GM_FLOATS,iVar6 / 10 + 0x11,iVar4 + 4,iVar11 + -0xc)
        ;
      }
    }
  }
  if ((DAT_GameCore.gameMode_2 != GM_BUILDERUnk) ||
     (DAT_MapPropertiesState.SEC_U3_MapType2_1 != MT_SIEGE)) {
    if (DAT_BuildingsState.buildings[tileIndex].sleeping == false) {
      if ((DAT_BuildingsState.buildings[tileIndex].currentlyNeededEmployeeCount == 0) ||
         (DAT_GameCore.field66_0x108 == 0)) goto LAB_004e58bb;
      iVar11 = DAT_TileMapState.field161_0x5549c0 + 0x128;
      maskGmID = GID_FLOATS_NEW;
      iVar9 = (iVar5 - DAT_BuildingDefinedData.DAT_BuildingHeights
                       [(short)DAT_BuildingsState.buildings[tileIndex].buildingType]) - yUnk;
      iVar6 = DAT_TileMapState.field161_0x5549c0 + 0x118;
      GVar12 = GID_FLOATS_NEW;
    }
    else {
      uVar8 = DAT_TileMapState.field161_0x5549c0 - 1U & 0x80000007;
      if ((int)uVar8 < 0) {
        uVar8 = (uVar8 - 1 | 0xfffffff8) + 1;
      }
      iVar11 = uVar8 + 0xd3;
      maskGmID = GID_FLOAT_POP_CIRC;
      iVar9 = (iVar5 - DAT_BuildingDefinedData.DAT_BuildingHeights
                       [(short)DAT_BuildingsState.buildings[tileIndex].buildingType]) - yUnk;
      iVar6 = uVar8 + 0xcb;
      GVar12 = GID_FLOAT_POP_CIRC;
    }
    UI::Rendering::TextureRenderCore::renderGMWithAlphaMask
              (&DAT_TextureRenderCoreObject,GVar12,iVar6,iVar4 + -0x23,iVar9 + -0x2a,maskGmID,iVar11
               ,0);
  }
LAB_004e58bb:
  sVar1 = DAT_BuildingsState.buildings[tileIndex].field68_0xc2;
  if (sVar1 == 1) {
    iVar11 = DAT_TileMapState.field161_0x5549c0 + 0x10;
    iVar6 = DAT_TileMapState.field161_0x5549c0;
  }
  else {
    if (sVar1 != 2) {
      return;
    }
    iVar11 = DAT_TileMapState.field161_0x5549c0 + 0x84;
    iVar6 = DAT_TileMapState.field161_0x5549c0 + 0x74;
  }
  UI::Rendering::TextureRenderCore::renderGMWithAlphaMask
            (&DAT_TextureRenderCoreObject,GID_FLOATS_NEW,iVar6,iVar4 + -0x23,
             ((iVar5 - DAT_BuildingDefinedData.DAT_BuildingHeights
                       [(short)DAT_BuildingsState.buildings[tileIndex].buildingType]) - xUnk) +
             -0x2a,GID_FLOATS_NEW,iVar11,0);
  DAT_BuildingsState.buildings[tileIndex].field68_0xc2 = 0;
  return;
}


// ================= _HoldStrong::Rendering::ViewportRenderState::renderMap @ 004e8cf0 =================

/* WARNING: Restarted to delay deadcode elimination for space: ram */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall _HoldStrong::Rendering::ViewportRenderState::renderMap(ViewportRenderState *this)

{
  ushort *puVar1;
  EntityTypeShort EVar2;
  UnitStateShort UVar3;
  short sVar4;
  short sVar5;
  UnitTypeShort UVar6;
  BuildingTypeShort BVar7;
  ushort uVar8;
  ushort uVar9;
  GmID GVar10;
  bool bVar11;
  bool bVar12;
  bool bVar13;
  bool bVar14;
  byte bVar15;
  short *psVar16;
  int iVar17;
  int iVar18;
  int iVar19;
  byte bVar20;
  short sVar21;
  int iVar22;
  int iVar23;
  int *piVar24;
  uint uVar25;
  int iVar26;
  int iVar27;
  short sVar28;
  int extraout_EDX;
  int iVar29;
  int iVar30;
  int iVar31;
  int iVar32;
  uint uVar33;
  short sVar34;
  int iVar35;
  uint uVar36;
  int iVar37;
  int local_60;
  int local_5c;
  uint local_58;
  uint local_54;
  int _vpWidthPlus1_1;
  int local_48;
  uint _displayLayerLogicalValue;
  int _zoomOffset;
  int local_2c;
  int local_24;
  int *local_20;
  int local_1c;
  int local_14;
  uint local_c;
  int local_8;
  
  iVar35 = 0;
  iVar32 = 0;
  _displayLayerLogicalValue = 0;
  local_1c = 0;
  local_5c = 600;
  bVar13 = false;
  local_8 = 0;
  _zoomOffset = 0;
  uVar8 = 0;
  if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_1024x768) {
    local_5c = 0x300;
  }
  else if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_1280x1024) {
    local_5c = 0x400;
  }
  else if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_1600x1200) {
    local_5c = 0x4b0;
  }
  else if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_1280x720) {
    local_5c = 0x2d0;
  }
  else if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_1440x900) {
    local_5c = 900;
  }
  else if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_1920x1080) {
    local_5c = 0x438;
  }
  else if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_1920x1200) {
    local_5c = 0x4b0;
  }
  else if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_2560x1440) {
    local_5c = 0x5a0;
  }
  else if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_2560x1600) {
    local_5c = 0x640;
  }
  else if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_1366x768) {
    local_5c = 0x300;
  }
  else if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_1680x1050) {
    local_5c = 0x41a;
  }
  else if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_1600x900) {
    local_5c = 900;
  }
  else if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_1360x768) {
    local_5c = 0x300;
  }
  else if (DAT_WindowAndDirectDraw.currentGameResolution == SRE_1024x600) {
    local_5c = 600;
  }
  updateWaterAnimationFrames(&DAT_ViewportRenderState);
  assignRandomTiles(&DAT_ViewportRenderState);
  iVar37 = DAT_ViewportRenderState.viewportState.viewportWidth;
  iVar27 = DAT_ViewportRenderState.viewportState.viewportHeight;
  if ((DAT_TileMapState.flatViewToggleValue1 != 0) && (DAT_TileMapState.flatViewToggleValue2 != 0))
  {
    bVar13 = true;
  }
  if (DAT_ViewportRenderState.viewportState.isZoomedOutUnk != 0) {
    iVar32 = 4;
    _zoomOffset = 4;
  }
  _vpWidthPlus1_1 = DAT_ViewportRenderState.viewportState.viewportHeight + 1;
  DAT_ViewportRenderState.viewportState.unknownScreenXRelated = iVar32 * 0x20 + 0x46;
  iVar32 = DAT_ViewportRenderState.viewportState.viewportWidth + 0x2a;
  DAT_RenderMap_DrawSomeY = 8;
  if (DAT_TileMapState.mapOrientation == 0) {
LAB_004e8e99:
    iVar22 = 8;
  }
  else if (DAT_TileMapState.mapOrientation == 6) {
    iVar22 = 0x13a18;
  }
  else if (DAT_TileMapState.mapOrientation == 4) {
    iVar22 = 0x27428;
  }
  else {
    iVar22 = 0x3ae38;
    if (DAT_TileMapState.mapOrientation != 2) goto LAB_004e8e99;
  }
  if (DAT_ViewportRenderState.viewportState.field37_0x94 != 0) {
    if (DAT_ViewportRenderState.viewportState.isZoomedOutUnk == 0) {
      iVar35 = 0x40;
      local_1c = 8;
    }
    else {
      iVar35 = 0x80;
      local_1c = 0x10;
    }
    DAT_RenderMap_DrawSomeY = iVar35 + 8;
  }
                    /* ***
                       This piece of logic together with the huge array in the ViewportState gets
                       the tile the top left corner of the screen is showing, offset by some margin
                       to the right, not sure why that applies */
  iVar22 = ((int)(DAT_ViewportRenderState.viewportState.viewportX +
                 (DAT_ViewportRenderState.viewportState.viewportX >> 0x1f & 0x1fU)) >> 5) + iVar22 +
           -2 + ((int)(DAT_ViewportRenderState.viewportState.viewportY + iVar35 +
                      (DAT_ViewportRenderState.viewportState.viewportY + iVar35 >> 0x1f & 0xfU)) >>
                4) * 0x191;
  resetBatchedRender(&DAT_ViewportRenderState);
  if (DAT_TileMapState.mapOrientation == 6) {
    iVar30 = -DAT_ViewportRenderState.viewportState.someYOffset;
    iVar23 = DAT_ViewportRenderState.viewportState.someXOffset;
  }
  else if (DAT_TileMapState.mapOrientation == 4) {
    iVar23 = -DAT_ViewportRenderState.viewportState.someYOffset;
    iVar30 = -DAT_ViewportRenderState.viewportState.someXOffset;
  }
  else {
    iVar23 = DAT_ViewportRenderState.viewportState.someYOffset;
    iVar30 = DAT_ViewportRenderState.viewportState.someXOffset;
    if (DAT_TileMapState.mapOrientation == 2) {
      iVar23 = -DAT_ViewportRenderState.viewportState.someXOffset;
      iVar30 = DAT_ViewportRenderState.viewportState.someYOffset;
    }
  }
  DAT_ViewportRenderState.viewportState.tileCenterX =
       iVar23 + (DAT_ViewportRenderState.screenPointToTileNumber[extraout_EDX + -6] -
                DAT_ViewportRenderState.translationMatrix
                [DAT_ViewportRenderState.tileTranslationMatrix_YComponent
                 [DAT_ViewportRenderState.screenPointToTileNumber[extraout_EDX + -6]]].addXgetTile);
  DAT_ViewportRenderState.viewportState.tileCenterY =
       iVar30 + DAT_ViewportRenderState.tileTranslationMatrix_YComponent
                [DAT_ViewportRenderState.screenPointToTileNumber[extraout_EDX + -6]];
  DAT_TextureRenderCoreObject.isZoom2 = DAT_ViewportRenderState.viewportState.isZoomedOutUnk;
  if (DAT_ViewportRenderState.viewportState.isZoomedOutUnk == 0) {
    iVar23 = DAT_WindowAndDirectDraw.resolutionY + 0x18;
  }
  else {
    iVar23 = DAT_WindowAndDirectDraw.resolutionY * 2 + 0x20;
  }
  UI::Rendering::TextureRenderCore::setMapSurfaceHeightRange
            (&DAT_TextureRenderCoreObject,iVar35,iVar23);
  DAT_ViewportRenderState.viewportState.ptrColor =
       DAT_WindowAndDirectDraw.surfacePointer_mapGame +
       DAT_ViewportRenderState.viewportState.currentCameraOffsetX + DAT_MouseState.screenSpaceX +
       (DAT_ViewportRenderState.viewportState.currentCameraOffsetY + DAT_MouseState.screenSpaceY) *
       0xfd8;
  DAT_ViewportRenderState.viewportState.mouseRayBuildingID = 0;
  DAT_ViewportRenderState.viewportState.mouseRayUnitID = 0;
  DAT_TextureRenderCoreObject.drawBufferChoiceValue = RT_MAP_GAME;
  iVar35 = 1;
  if (1 < (int)DAT_UnitsState.maxUnitCount) {
    psVar16 = &DAT_UnitsState.units[1].drawX;
    do {
      if (psVar16[0x3c] != ULS_INVISIBLE) {
        *psVar16 = 0;
        psVar16[1] = 0;
        psVar16[2] = 0;
        psVar16[3] = 0;
      }
      iVar35 = iVar35 + 1;
      psVar16 = psVar16 + 0x248;
    } while (iVar35 < (int)DAT_UnitsState.maxUnitCount);
  }
  iVar35 = 1;
  if (1 < DAT_BuildingsState.maxBuildingsCount) {
    psVar16 = &DAT_BuildingsState.buildings[1].surfaceAreaUnk;
    do {
      *psVar16 = 0;
      iVar35 = iVar35 + 1;
      psVar16 = psVar16 + 0x196;
    } while (iVar35 < DAT_BuildingsState.maxBuildingsCount);
  }
  while ((local_1c < iVar32 &&
         ((renderUnits(&DAT_ViewportRenderState), local_1c < iVar37 ||
          ((DAT_TileMapState.LogicLayer
            [DAT_ViewportRenderState.screenPointToTileNumber[_zoomOffset + iVar22]] & 0x30) == 0))))
        ) {
    iVar35 = iVar27 + 1;
    DAT_RenderMap_DrawSomeX = DAT_ViewportRenderState.viewportState.unknownScreenXRelated;
    iVar23 = _zoomOffset;
    if (_vpWidthPlus1_1 == iVar35) {
      DAT_RenderMap_DrawSomeX = DAT_ViewportRenderState.viewportState.unknownScreenXRelated + 0x10;
      iVar35 = iVar27;
    }
    for (; iVar23 < iVar35; iVar23 = iVar23 + 1) {
      iVar30 = DAT_ViewportRenderState.screenPointToTileNumber[iVar23 + iVar22 + -8];
      DAT_00ed3148 = DAT_TileMapState.LogicLayer[iVar30];
      if ((DAT_00ed3148 & 0x30) == 0) {
                    /* draw every tile */
        DAT_GmImageAddressToBeRendered = (uint)DAT_TileMapState.GfxLayer[iVar30];
        if ((iVar23 < 2) || (bVar12 = true, iVar35 + -2 <= iVar23)) {
          bVar12 = false;
        }
        if (DAT_ViewportRenderState.DAT_MapEditorDisplayLayer != 0) {
          if (DAT_ViewportRenderState.DAT_MapEditorDisplayLayer == 1) {
            _displayLayerLogicalValue = (uint)(short)DAT_TileMapState.PathConnectionLayer[iVar30];
          }
          else if (DAT_ViewportRenderState.DAT_MapEditorDisplayLayer == 2) {
            _displayLayerLogicalValue = (uint)(char)DAT_TileMapState.PathLinkageLayer[iVar30];
          }
          if (_displayLayerLogicalValue != 0) {
            if (DAT_ViewportRenderState.DAT_MapEditorDisplayLayer == 2) {
              _displayLayerLogicalValue = 0xff - (_displayLayerLogicalValue & 0xff);
              if (DAT_TileMapState.mapOrientation == 2) {
                iVar26 = 6;
LAB_004e91cc:
                bVar15 = Global::RotateByteLeft((byte)_displayLayerLogicalValue,iVar26);
                _displayLayerLogicalValue = (uint)bVar15;
              }
              else {
                if (DAT_TileMapState.mapOrientation == 4) {
                  iVar26 = 4;
                  goto LAB_004e91cc;
                }
                if (DAT_TileMapState.mapOrientation == 6) {
                  iVar26 = 2;
                  goto LAB_004e91cc;
                }
              }
              if (0xff < (int)_displayLayerLogicalValue) {
                _displayLayerLogicalValue = _displayLayerLogicalValue - 0x100;
              }
              DAT_GmImageAddressToBeRendered =
                   GMTotalPicturesProcessed[0x26] + 0x40 + _displayLayerLogicalValue;
            }
            else {
              _displayLayerLogicalValue = _displayLayerLogicalValue & 0x3f;
              DAT_GmImageAddressToBeRendered =
                   GMTotalPicturesProcessed[0x26] + _displayLayerLogicalValue;
            }
          }
        }
        iVar26 = GMTotalPicturesProcessed[0x9d];
        local_58 = (uint)DAT_TileMapState.EntityLayer[iVar30];
        iVar19 = (int)(short)DAT_TileMapState.OrganismLayer[iVar30];
        local_2c = 0;
        DAT_00ed3154 = 0;
        if ((DAT_00ed3148 & 0xa0108001) == 0) {
LAB_004e97e2:
          uVar36 = (uint)DAT_TileMapState.HeightLayer[iVar30];
          if (((DAT_00ed3148 & 0x200) != 0) &&
             ((DAT_TileMapState.MiscDisplayLayer[iVar30] & 0x3c0) != 0)) {
            uVar36 = uVar36 - 8;
          }
          DAT_RenderMap_YOffset = DAT_TileMapState.heightBasedScreenYOffset[uVar36];
          if (((DAT_TileMapState.MiscDisplayLayer[iVar30] & 0x20) == 0) ||
             (DAT_TileMapState.field93_0x5548c8 != 0)) {
            DAT_00ed3154 = 0;
          }
          else {
            DAT_00ed3154 = 0x5a;
          }
          DAT_00ed3170 = (uint)DAT_TileMapState.ShowHiLayer[iVar30];
        }
        else if ((DAT_00ed3148 & 1) == 0) {
          if ((DAT_00ed3148 & 0x100000) == 0) {
            if (DAT_00ed3148 != 0xa0008000) goto LAB_004e97e2;
            DAT_RenderMap_YOffset =
                 DAT_TileMapState.heightBasedScreenYOffset[DAT_TileMapState.HeightLayer[iVar30]];
            DAT_00ed3170 = (uint)DAT_TileMapState.ShowHiLayer[iVar30];
            bVar15 = (byte)DAT_TileMapState.RandomLayer[iVar30];
            bVar20 = bVar15 & 7;
            if (DAT_ViewportRenderState.field55_0x18b764 != 0) {
              DAT_TileMapState.WallGFXLayer[iVar30] = DAT_TileMapState.WallGFXLayer[iVar30] + 1;
            }
            DAT_00ed314c = (uint)DAT_TileMapState.WallGFXLayer[iVar30];
            if ((bVar15 & 7) == 0) {
              if (0x1fe < DAT_00ed314c) {
                DAT_TileMapState.WallGFXLayer[iVar30] = 0;
                DAT_00ed314c = 0;
              }
              DAT_GmImageAddressToBeRendered =
                   (int)(char)DAT_MapRenderDefinedData.field615_0x724[DAT_00ed314c] +
                   (uint)DAT_TileMapState.GfxLayer[iVar30];
            }
            else {
              if (bVar20 == 1) {
                if (0x1fe < DAT_00ed314c) {
                  DAT_TileMapState.WallGFXLayer[iVar30] = 0;
                  DAT_00ed314c = 0;
                }
                bVar15 = DAT_MapRenderDefinedData.field616_0x924[DAT_00ed314c];
              }
              else {
                if ((bVar20 != 4) && (bVar20 != 5)) {
                  if (0x7e < DAT_00ed314c) {
                    DAT_TileMapState.WallGFXLayer[iVar30] = 0;
                    DAT_00ed314c = 0;
                  }
                  DAT_GmImageAddressToBeRendered =
                       (int)(char)DAT_MapRenderDefinedData.field617_0xb24[DAT_00ed314c] +
                       (uint)DAT_TileMapState.GfxLayer[iVar30];
                  goto LAB_004e9845;
                }
                if (0xfe < DAT_00ed314c) {
                  DAT_TileMapState.WallGFXLayer[iVar30] = 0;
                  DAT_00ed314c = 0;
                }
                bVar15 = DAT_MapRenderDefinedData.field617_0xb24[DAT_00ed314c];
              }
              DAT_GmImageAddressToBeRendered =
                   (int)(char)bVar15 + (uint)DAT_TileMapState.GfxLayer[iVar30];
            }
          }
          else {
            DAT_00ed3170 = (uint)DAT_TileMapState.ShowHiLayer[iVar30];
            DAT_RenderMap_YOffset =
                 DAT_TileMapState.heightBasedScreenYOffset[DAT_TileMapState.HeightLayer[iVar30]];
            bVar15 = DAT_TileMapState.Logic2Layer[iVar30];
            if ((bVar15 & 200) == 0) {
              if ((bVar15 & 7) == 0) {
                if ((bVar15 & 0x10) == 0) {
                  if ((bVar15 & 0x20) != 0) {
                    bVar15 = (byte)DAT_TileMapState.MiscDisplayLayer[iVar30];
                    DAT_00ed314c = (uint)(DAT_TileMapState.WallGFXLayer[iVar30] >> 10) +
                                   DAT_ViewportRenderState.unknownCounterUntil_0x10 / 2;
                    uVar36 = DAT_00ed314c & 0x80000007;
                    if ((int)uVar36 < 0) {
                      uVar36 = (uVar36 - 1 | 0xfffffff8) + 1;
                    }
                    DAT_GmImageAddressToBeRendered = uVar36 + DAT_TileMapState.GfxLayer[iVar30];
                    goto LAB_004e96a7;
                  }
                }
                else {
                  DAT_00ed3154 = -(uint)((DAT_TileMapState.MiscDisplayLayer[iVar30] & 0x20) != 0) &
                                 0x5a;
                  DAT_00ed314c = (uint)DAT_TileMapState.WallGFXLayer[iVar30] +
                                 DAT_ViewportRenderState.unknownCounterUntil_0x10;
                  uVar36 = DAT_00ed314c & 0x8000000f;
                  if ((int)uVar36 < 0) {
                    uVar36 = (uVar36 - 1 | 0xfffffff0) + 1;
                  }
                  DAT_GmImageAddressToBeRendered = uVar36 + DAT_TileMapState.GfxLayer[iVar30];
                }
              }
              else {
                bVar15 = (byte)DAT_TileMapState.MiscDisplayLayer[iVar30];
                DAT_00ed314c = (uint)DAT_TileMapState.WallGFXLayer[iVar30] +
                               DAT_ViewportRenderState.unknownCounterUntil_0x10 / 2;
                uVar36 = DAT_00ed314c & 0x80000007;
                if ((int)uVar36 < 0) {
                  uVar36 = (uVar36 - 1 | 0xfffffff8) + 1;
                }
                DAT_GmImageAddressToBeRendered = uVar36 + DAT_TileMapState.GfxLayer[iVar30];
LAB_004e96a7:
                DAT_00ed3154 = -(uint)((bVar15 & 0x20) != 0) & 0x5a;
              }
            }
            else {
              DAT_00ed3154 = -(uint)((DAT_TileMapState.MiscDisplayLayer[iVar30] & 0x20) != 0) & 0x5a
              ;
              DAT_00ed314c = (uint)DAT_TileMapState.WallGFXLayer[iVar30] +
                             DAT_ViewportRenderState.unknownCounterUntil_0x10;
              uVar36 = DAT_00ed314c & 0x8000000f;
              if ((int)uVar36 < 0) {
                uVar36 = (uVar36 - 1 | 0xfffffff0) + 1;
              }
              DAT_GmImageAddressToBeRendered = uVar36 + DAT_TileMapState.GfxLayer[iVar30];
            }
            Audio::SFX::SFXState::notifyAmbientSoundEvent(&DAT_SFXState,7);
            iVar26 = GMTotalPicturesProcessed[0x9d];
          }
        }
        else {
          uVar36 = (uint)(short)DAT_TileMapState.RandomLayer[iVar30];
          INT_00ed315c = uVar36 & 0x7f;
          DAT_00ed314c = uVar36 & 0xf;
          DAT_RenderMap_YOffset = 0;
          DAT_00ed3170 = 8;
          if ((DAT_TileMapState.Logic2Layer[iVar30] & 8) == 0) {
            uVar9 = DAT_TileMapState.MiscDisplayLayer[iVar30];
            if ((char)uVar9 < '\0') {
              DAT_GmImageAddressToBeRendered =
                   (uint)DAT_TileMapState.GfxLayer[iVar30] +
                   DAT_MapRenderDefinedData.field205_0x4dc
                   [(int)(DAT_ViewportRenderState.unknownCounterUntil_0x24 + DAT_00ed314c / 2) % 0xc
                   ];
            }
            else if ((uVar9 & 0x40) == 0) {
              if ((uVar9 & 0x100) == 0) {
                if ((uVar9 & 0x200) == 0) {
                  DAT_00ed314c = uVar36 & 7;
                  piVar24 = DAT_ViewportRenderState.landscapeSeaWhiteCapsAnimationFrames;
                  iVar26 = 9;
                  do {
                    if (iVar30 == piVar24[-0x3c]) {
                      local_2c = *piVar24 + 1 + (uVar36 & 3) * 8;
                    }
                    if (iVar30 == piVar24[-0x3b]) {
                      local_2c = piVar24[1] + 1 + (uVar36 & 3) * 8;
                    }
                    if (iVar30 == piVar24[-0x3a]) {
                      local_2c = piVar24[2] + 1 + (uVar36 & 3) * 8;
                    }
                    if (iVar30 == piVar24[-0x39]) {
                      local_2c = piVar24[3] + 1 + (uVar36 & 3) * 8;
                    }
                    if (iVar30 == piVar24[-0x38]) {
                      local_2c = piVar24[4] + 1 + (uVar36 & 3) * 8;
                    }
                    piVar24 = piVar24 + 5;
                    iVar26 = iVar26 + -1;
                  } while (iVar26 != 0);
                }
              }
              else {
                DAT_GmImageAddressToBeRendered =
                     (uint)DAT_TileMapState.GfxLayer[iVar30] +
                     DAT_MapRenderDefinedData.field614_0x6a4
                     [DAT_ViewportRenderState.unknownCounterUntil_0x20] * 0x22;
              }
            }
            else {
              uVar36 = (uint)DAT_TileMapState.GfxLayer[iVar30];
              if (uVar36 == GMTotalPicturesProcessed[0xa6] + 0x5dcU) {
                uVar33 = DAT_ViewportRenderState.unknownCounterUntil_0x24 + INT_00ed315c &
                         0x8000001f;
                if ((int)uVar33 < 0) {
                  uVar33 = (uVar33 - 1 | 0xffffffe0) + 1;
                }
                iVar26 = (int)uVar33 / 6 + ((int)uVar33 >> 0x1f);
                if ((int)uVar33 < 0x12) {
                  DAT_GmImageAddressToBeRendered =
                       uVar36 + (iVar26 - ((int)uVar33 >> 0x1f)) * -6 + uVar33;
                }
                else {
LAB_004e941f:
                  iVar26 = (iVar26 >> 1) - (iVar26 >> 0x1f);
LAB_004e9428:
                  DAT_GmImageAddressToBeRendered =
                       *(int *)((int)&DAT_MapRenderDefinedData +
                               (uVar33 + iVar26 * -0xc) * 4 + 0x4dc) + 0x5d0 +
                       GMTotalPicturesProcessed[0xa6];
                }
              }
              else if (uVar36 == GMTotalPicturesProcessed[0xa6] + 0x5e2U) {
                uVar33 = DAT_ViewportRenderState.unknownCounterUntil_0x24 + INT_00ed315c &
                         0x8000001f;
                if ((int)uVar33 < 0) {
                  uVar33 = (uVar33 - 1 | 0xffffffe0) + 1;
                }
                iVar26 = (int)uVar33 / 0xc;
                if (0x11 < (int)uVar33) goto LAB_004e9428;
                DAT_GmImageAddressToBeRendered = uVar36 + iVar26 * -0xc + uVar33;
              }
              else if (uVar36 == GMTotalPicturesProcessed[0xa6] + 0x5eeU) {
                uVar33 = DAT_ViewportRenderState.unknownCounterUntil_0x24 + INT_00ed315c &
                         0x8000001f;
                if ((int)uVar33 < 0) {
                  uVar33 = (uVar33 - 1 | 0xffffffe0) + 1;
                }
                if (0x11 < (int)uVar33) {
                  iVar26 = (int)uVar33 / 6 + ((int)uVar33 >> 0x1f);
                  goto LAB_004e941f;
                }
                DAT_GmImageAddressToBeRendered = uVar36 + ((int)uVar33 / 0x12) * -0x12 + uVar33;
              }
            }
          }
          else {
            DAT_00ed3154 = -(uint)((DAT_TileMapState.MiscDisplayLayer[iVar30] & 0x20) != 0) & 0x5a;
            DAT_00ed314c = DAT_ViewportRenderState.unknownCounterUntil_0x10 + DAT_00ed314c;
            if (0xf < (int)DAT_00ed314c) {
              DAT_00ed314c = DAT_00ed314c - 0x10;
            }
            DAT_GmImageAddressToBeRendered = DAT_TileMapState.GfxLayer[iVar30] + DAT_00ed314c;
          }
          Audio::SFX::SFXState::notifyAmbientSoundEvent(&DAT_SFXState,2);
          iVar26 = GMTotalPicturesProcessed[0x9d];
        }
LAB_004e9845:
        local_54 = (uint)(short)DAT_TileMapState.BuildingLayer[iVar30];
        if (bVar13) {
          DAT_RenderMap_YOffset = 8;
          if (DAT_ViewportRenderState.DAT_MapEditorDisplayLayer == 0) {
            uVar36 = (uint)(short)DAT_TileMapState.RandomLayer[iVar30];
            DAT_00ed314c = uVar36 & 0xf;
            DAT_00ed3170 = 0;
            DAT_00ed3154 = 0;
            if ((local_54 == 0) || ((DAT_00ed3148 & 0x40000000) != 0)) {
              if ((DAT_00ed3148 & 0x100) == 0) {
                if ((DAT_00ed3148 & 0x80) != 0) {
                  iVar26 = (int)(short)DAT_TileMapState.OrganismLayer[iVar30];
                  if (iVar26 < 2000) {
                    iVar26 = Map::LandscapeState::getRandomRockImageOffset
                                       (&DAT_LandscapeState,(uVar36 & 3) + 1);
                    DAT_GmImageAddressToBeRendered = iVar26 + -1 + GMTotalPicturesProcessed[0x38];
                  }
                  else {
                    iVar26 = iVar26 * 0x20;
                    if (1 < *(short *)((int)&DAT_LandscapeState.trees[0x636].appleTreeColorVariation
                                      + iVar26 + 2)) {
                      iVar17 = Map::LandscapeState::getRandomRockImageOffset
                                         (&DAT_LandscapeState,(uVar36 & 3) + 1);
                      DAT_GmImageAddressToBeRendered =
                           iVar17 + -1 +
                           GMTotalPicturesProcessed
                           [*(short *)((int)&DAT_LandscapeState.trees[0x636].animationFrameUnk +
                                      iVar26 + 2)];
                    }
                  }
                }
              }
              else if ((DAT_00ed3148 & 0x800) == 0) {
                if ((DAT_00ed3148 & 0x200) == 0) {
                  if (DAT_TileMapState.DamageLayer[iVar30] != 0) {
                    DAT_00ed3148 = DAT_00ed3148 & 1;
                    DAT_GmImageAddressToBeRendered = (uVar36 & 1) + 0x2c + iVar26;
                  }
                }
                else {
                  DAT_00ed3148 = DAT_00ed3148 & 1;
                  if (DAT_TileMapState.DamageLayer[iVar30] == 0) {
                    DAT_GmImageAddressToBeRendered = (uVar36 & 3) + 0x24 + iVar26;
                  }
                  else {
                    DAT_GmImageAddressToBeRendered = (uVar36 & 1) + 0x2c + iVar26;
                  }
                }
              }
              else {
                DAT_00ed3148 = DAT_00ed3148 & 1;
                if ((DAT_GmImageAddressToBeRendered == GMTotalPicturesProcessed[0xc] + 0x86U) ||
                   (DAT_GmImageAddressToBeRendered == GMTotalPicturesProcessed[0xc] + 0x88U)) {
                  DAT_GmImageAddressToBeRendered = iVar26 + 0x2a;
                }
                else {
                  DAT_GmImageAddressToBeRendered = iVar26 + 0x28;
                }
              }
            }
            else {
              BVar7 = DAT_BuildingsState.buildings[local_54].buildingType;
              iVar17 = DAT_MapRenderDefinedData.DAT_BuildingRenderSomeTypeArray[(short)BVar7];
              if (iVar17 == 3) {
                uVar36 = (uint)((DAT_TileMapState.MiscDisplayLayer[iVar30] & 4) != 0);
                if (BVar7 == BT_WOODCUTTERSHUT) {
                  DAT_GmImageAddressToBeRendered = iVar26 + 0x18 + uVar36;
                }
                else if (BVar7 == BT_HUNTERSHUT) {
                  DAT_GmImageAddressToBeRendered = iVar26 + 0x1a + uVar36;
                }
                else if (BVar7 == BT_DAIRYFARM) {
                  DAT_GmImageAddressToBeRendered = iVar26 + 0x1c + uVar36;
                }
                else {
                  DAT_GmImageAddressToBeRendered = iVar26 + 0x1e + uVar36;
                }
              }
              else if (-1 < iVar17) {
                DAT_GmImageAddressToBeRendered =
                     (uVar36 & 3) + iVar26 + ((local_54 & 1) + iVar17 * 2) * 4;
              }
            }
          }
          else {
            DAT_00ed3170 = 0;
            DAT_00ed3154 = 0;
          }
        }
        DAT_RenderMap_ImageID = (uint)DAT_TileMapState.ConstructionGFXLayer[iVar30];
        bVar11 = false;
        bVar14 = false;
        if (DAT_RenderMap_ImageID == 0) {
          if ((((DAT_00ed3148 & 0x4000) != 0) && (DAT_TileMapState.field159_0x5549b8 != 0)) &&
             ((DAT_GameSynchronyState.currentGameMode == GM_SOLITARY ||
              (iVar26 = Map::TileMapState::returnOwnedMoatAtTile(&DAT_TileMapState,iVar30),
              DAT_GameState.mapAndTime.playerTeams[(char)DAT_TileMapState.moats[iVar26].owner] ==
              DAT_GameState.mapAndTime.playerTeams[DAT_GameSynchronyState.currentPlayerSlotID])))) {
            DAT_RenderMap_ImageID = 0x39;
            goto LAB_004e9b3c;
          }
        }
        else if ((DAT_TileMapState.buildingPlacementFail == FALSE) ||
                ((DAT_TileMapState.MiscDisplayLayer[iVar30] & 0x8000) != 0)) {
          DAT_GmImageAddressToBeRendered = DAT_RenderMap_ImageID;
          if (((DAT_00ed3148 & 0x100) != 0) && (!bVar13)) {
            DAT_RenderMap_YOffset =
                 DAT_TileMapState.heightBasedScreenYOffset
                 [DAT_TileMapState.DefaultHeightLayer[iVar30]];
          }
        }
        else {
LAB_004e9b3c:
          bVar11 = true;
          bVar14 = true;
        }
        local_60 = (int)(short)DAT_TileMapState.UnitLayer[iVar30];
        if (((local_60 != 0) && (local_60 == DAT_UnitsState.DAT_LastSelectedUnitID)) &&
           (DAT_MenuModalComposition1.activeModalDialogID == MMT_DEBUG_DATA_UNIT_DATA)) {
          DAT_GmImageAddressToBeRendered =
               ((byte)DAT_UnitsState.units[local_60].moveDelay & 0x3f) +
               GMTotalPicturesProcessed[0x26];
        }
        if ((((DAT_00ed3148 & 8) != 0) &&
            ((DAT_TileMapState.MiscDisplayLayer[iVar30] & 0x2000) == 0)) && (!bVar13)) {
          DAT_RenderMap_YOffset =
               DAT_TileMapState.heightBasedScreenYOffset[DAT_TileMapState.HeightLayer[iVar30] + 4];
        }
        if (local_54 != 0) {
          uVar8 = *DAT_ViewportRenderState.viewportState.ptrColor;
          *DAT_ViewportRenderState.viewportState.ptrColor = COL_MAGENTA.shortValue;
        }
        if (((DAT_00ed3170 != 0xff) && (bVar12)) &&
           (UI::Rendering::RenderTerrainTilesCenterPiece(), bVar11)) {
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,GID_FLOATS,DAT_RenderMap_ImageID,
                     DAT_RenderMap_DrawSomeX,
                     (DAT_00ed3154 - DAT_RenderMap_YOffset) + DAT_RenderMap_DrawSomeY,0x18);
        }
        if ((((DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].direction != 0) &&
             (local_54 == 0)) && (bVar12)) && (!bVar11)) {
          iVar26 = (int)DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].tileOffset;
                    /* renders preview of selected object */
          UI::Rendering::TextureRenderCore::renderFunctionResponsibleForManyGameObjects
                    (&DAT_TextureRenderCoreObject,
                     (char)DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].
                           horizontalOffsetImage + DAT_RenderMap_DrawSomeX,
                     ((DAT_00ed3154 - DAT_RenderMap_YOffset) - iVar26) + DAT_RenderMap_DrawSomeY,
                     (int)(char)DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].buildingWidth
                     ,iVar26 + 7,
                     (ushort *)
                     (DAT_GMImageOffsets[DAT_GmImageAddressToBeRendered] + 0x200 +
                     (int)DAT_TextureRenderCoreObject.gmProcessedImageData));
        }
        if (local_2c != 0) {
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_ANIM_WHITECAPS,local_2c,
                     (DAT_RenderMap_DrawSomeX -
                     DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray[0xad].originX) + 0xf,
                     (DAT_RenderMap_DrawSomeY -
                     DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray[0xad].originY) + 7);
        }
        if (local_54 != 0) {
          if (*DAT_ViewportRenderState.viewportState.ptrColor == COL_MAGENTA.shortValue) {
            *DAT_ViewportRenderState.viewportState.ptrColor = uVar8;
          }
          else {
            DAT_ViewportRenderState.viewportState.mouseRayUnitID = 0;
            DAT_ViewportRenderState.viewportState.mouseRayBuildingID = local_54;
          }
        }
        if (((DAT_00ed3148 & 0x201) == 0) && (local_54 == 0)) {
          uVar9 = DAT_TileMapState.MiscDisplayLayer[iVar30];
          if (((uVar9 & 0x3c0) != 0) &&
             ((((DAT_RenderMap_ImageID == 0 ||
                (((DAT_00ed3148 & 0x4000) != 0 && (DAT_TileMapState.field159_0x5549b8 != 0)))) &&
               ((DAT_00ed3148 & 0x30) == 0)) && (!bVar13)))) {
            uVar36 = (uint)DAT_TileMapState.WallGFXLayer[iVar30];
            DAT_GmImageAddressToBeRendered = (uint)DAT_TileMapState.AlphaGFXLayer[iVar30];
            iVar17 = uVar36 - DAT_TileMapState.heightBasedScreenYOffset[uVar36];
            iVar26 = DAT_RenderMap_DrawSomeX;
            if ((uVar9 & 0x40) == 0) {
              if ((char)uVar9 < '\0') {
                iVar26 = (int)DAT_GMImageHeaders.imh
                              [DAT_GmImageAddressToBeRendered + GMTotalPicturesProcessed[0x36] + -1]
                              .height;
                    /* renders wall connections */
                UI::Rendering::TextureRenderCore::renderFunctionResponsibleForManyGameObjects
                          (&DAT_TextureRenderCoreObject,DAT_RenderMap_DrawSomeX,
                           ((iVar17 - uVar36) - iVar26) + DAT_00ed3154 + 0x62 +
                           DAT_RenderMap_DrawSomeY,
                           (int)DAT_GMImageHeaders.imh
                                [DAT_GmImageAddressToBeRendered +
                                 GMTotalPicturesProcessed[0x36] + -1].width,iVar26 - iVar17,
                           (ushort *)
                           (DAT_GMImageOffsets
                            [GMTotalPicturesProcessed[0x36] + -1 + DAT_GmImageAddressToBeRendered] +
                           (int)DAT_TextureRenderCoreObject.gmProcessedImageData));
                goto LAB_004e9e36;
              }
              if ((uVar9 & 0x100) == 0) {
                if ((uVar9 & 0x200) == 0) goto LAB_004e9e36;
                iVar17 = (iVar17 - uVar36) + DAT_00ed3154 + -1;
              }
              else {
                iVar17 = (iVar17 - uVar36) + DAT_00ed3154;
                iVar26 = DAT_RenderMap_DrawSomeX + 0x10;
              }
            }
            else {
              iVar17 = (iVar17 - uVar36) + DAT_00ed3154 + 7;
            }
            UI::Rendering::TextureRenderCore::renderGM
                      (&DAT_TextureRenderCoreObject,GM_CASTLE_ANIMS,DAT_GmImageAddressToBeRendered,
                       iVar26,iVar17 + DAT_RenderMap_DrawSomeY);
          }
        }
LAB_004e9e36:
        iVar26 = DAT_RenderMap_YOffset;
        uVar36 = (uint)DAT_TileMapState.FloatingLayer[iVar30];
        if (uVar36 != 0) {
          if ((DAT_TileMapState.refreshRelatedOne != 0) && (!bVar13)) {
            if ((DAT_TileMapState.LogicLayer[iVar30] & 0x10000000U) == 0) {
              if ((DAT_TileMapState.LogicLayer[iVar30] & 0x100U) != 0) {
                local_54 = (uint)(short)DAT_TileMapState.BuildingLayer[iVar30];
                if (local_54 == 0) {
                  iVar26 = DAT_RenderMap_YOffset + 4;
                }
                else if (DAT_BuildingsState.buildings[local_54].buildingType == BT_WOODGATE1) {
                  iVar26 = DAT_RenderMap_YOffset + 6;
                }
                else {
                  iVar26 = DAT_RenderMap_YOffset + 0x14;
                }
              }
            }
            else {
              local_54 = (uint)(short)DAT_TileMapState.BuildingLayer[iVar30];
              iVar17 = Map::Buildings::BuildingsState::getBuildingHeightForBuildingID(local_54);
              iVar26 = iVar26 + iVar17;
            }
          }
          do {
            uVar33 = DAT_ViewportRenderState.floatersArray[uVar36].variation;
            if ((uVar33 & 2) != 0) {
              if ((DAT_TileMapState.MiscDisplayLayer[iVar30] & 0x10) == 0) {
                if ((uVar33 & 4) != 0) {
                  DAT_RenderedUnitOwner =
                       ~-(uint)((uVar33 & 0x10) != 0) & DAT_GameSynchronyState.currentPlayerSlotID;
                  DAT_CurrentlyRenderedSpriteID = DAT_ViewportRenderState.floatersArray[uVar36].gmID
                  ;
                  uVar33 = DAT_ViewportRenderState.floatersArray[uVar36].variation;
                }
                if ((uVar33 & 0x20) == 0) {
                  if ((uVar33 & 0xffff0000) == 0) {
                    UI::Rendering::TextureRenderCore::renderGM
                              (&DAT_TextureRenderCoreObject,
                               DAT_ViewportRenderState.floatersArray[uVar36].gmID,
                               DAT_ViewportRenderState.floatersArray[uVar36].imageID,
                               DAT_ViewportRenderState.floatersArray[uVar36].originX +
                               DAT_RenderMap_DrawSomeX,
                               (DAT_ViewportRenderState.floatersArray[uVar36].originY - iVar26) +
                               DAT_RenderMap_DrawSomeY);
                  }
                  else {
                    UI::Rendering::TextureRenderCore::renderGMWithBlending
                              (&DAT_TextureRenderCoreObject,
                               DAT_ViewportRenderState.floatersArray[uVar36].gmID,
                               DAT_ViewportRenderState.floatersArray[uVar36].imageID,
                               DAT_ViewportRenderState.floatersArray[uVar36].originX +
                               DAT_RenderMap_DrawSomeX,
                               (DAT_ViewportRenderState.floatersArray[uVar36].originY - iVar26) +
                               DAT_RenderMap_DrawSomeY,(int)uVar33 >> 0x10);
                  }
                }
                else {
                  iVar17 = DAT_ViewportRenderState.floatersArray[uVar36].imageID;
                  GVar10 = DAT_ViewportRenderState.floatersArray[uVar36].gmID;
                  UI::Rendering::TextureRenderCore::renderGMWithAlphaMask
                            (&DAT_TextureRenderCoreObject,GVar10,iVar17,
                             DAT_ViewportRenderState.floatersArray[uVar36].originX +
                             DAT_RenderMap_DrawSomeX,
                             (DAT_ViewportRenderState.floatersArray[uVar36].originY - iVar26) +
                             DAT_RenderMap_DrawSomeY,GVar10,((int)uVar33 >> 0x10) + iVar17,0);
                }
              }
              else {
                scheduleUnitForBatchedRendering
                          (&DAT_ViewportRenderState,0,
                           DAT_ViewportRenderState.floatersArray[uVar36].originX +
                           DAT_RenderMap_DrawSomeX,
                           (DAT_ViewportRenderState.floatersArray[uVar36].originY - iVar26) +
                           DAT_RenderMap_DrawSomeY,
                           DAT_ViewportRenderState.floatersArray[uVar36].imageID,uVar33,
                           DAT_ViewportRenderState.floatersArray[uVar36].gmID,0);
              }
            }
            uVar36 = DAT_ViewportRenderState.floatersArray[uVar36].id;
          } while (uVar36 != 0);
        }
        iVar26 = 0;
        if (local_58 != 0) {
          while ((iVar17 = DAT_RenderMap_YOffset, iVar26 = iVar26 + 1, iVar26 < 10 &&
                 (DAT_EntityState.entityArray[local_58].logicalState != 0))) {
            if (((DAT_EntityState.entityArray[local_58].graphicType2 != 0) &&
                (((EVar2 = DAT_EntityState.entityArray[local_58].entityType, EVar2 == 0x1c ||
                  (EVar2 == ET_SEAGULLUnk)) || (EVar2 == ET_COW_FLYING)))) &&
               (DAT_EntityState.entityArray[local_58].imageID != 0)) {
              DAT_RenderedUnitOwner = DAT_EntityState.entityArray[local_58].colorUnk;
              DAT_CurrentlyRenderedSpriteID = (GmIDInt)DAT_EntityState.entityArray[local_58].gmID;
              if ((DAT_TileMapState.LogicLayer[iVar30] & 0x10000000U) == 0) {
                if ((DAT_TileMapState.LogicLayer[iVar30] & 0x100U) != 0) {
                  local_54 = (uint)(short)DAT_TileMapState.BuildingLayer[iVar30];
                  if (local_54 == 0) {
                    iVar17 = DAT_RenderMap_YOffset + 4;
                  }
                  else {
                    iVar17 = DAT_RenderMap_YOffset + 0x14;
                  }
                }
              }
              else {
                local_54 = (uint)(short)DAT_TileMapState.BuildingLayer[iVar30];
                iVar18 = Map::Buildings::BuildingsState::getBuildingHeightForBuildingID(local_54);
                iVar17 = iVar17 + iVar18;
              }
              scheduleUnitForBatchedRendering
                        (&DAT_ViewportRenderState,0xffffffff,
                         ((int)DAT_EntityState.entityArray[local_58].x1 -
                         (int)DAT_EntityState.entityArray[local_58].originX) +
                         DAT_RenderMap_DrawSomeX,
                         (((int)DAT_EntityState.entityArray[local_58].y1 -
                          (int)DAT_EntityState.entityArray[local_58].originY) - iVar17) +
                         DAT_RenderMap_DrawSomeY,(int)DAT_EntityState.entityArray[local_58].imageID,
                         0x14,0,0);
            }
            iVar17 = (int)DAT_EntityState.entityArray[local_58].nextEntityOnThisTileByID;
            if (((local_58 == iVar17) || (DAT_GameSynchronyState.syncStatus != 0)) ||
               (local_58 = iVar17, iVar17 == 0)) break;
          }
        }
        local_58 = (uint)DAT_TileMapState.EntityLayer[iVar30];
        if (((local_54 != 0) &&
            (DAT_BuildingsState.buildings[local_54].buildingType == BT_DRAWBRIDGE)) &&
           ((!bVar13 &&
            ((DAT_TileMapState.refreshRelatedOne != 0 &&
             ((DAT_TileMapState.MiscDisplayLayer[iVar30] & 0xc) == 4)))))) {
          renderGmOverlayBuilding2
                    (&DAT_ViewportRenderState,local_54,DAT_RenderMap_DrawSomeX,
                     DAT_00ed3154 + DAT_RenderMap_DrawSomeY);
        }
                    /* ------ BEGIN RENDER UNITS ------ */
        if ((local_60 != 0) &&
           (Map::Units::UnitsState::triggerDesyncIfTileUnitLinkageInvalid(&DAT_UnitsState,iVar30),
           0 < local_60)) {
          while (iVar26 = DAT_RenderMap_DrawSomeX,
                DAT_UnitsState.units[local_60].logicalState != ULS_INVISIBLE) {
            DAT_CurrentlyRenderedSpriteID = (GmIDInt)DAT_UnitsState.units[local_60].spriteID;
            local_2c = 0;
            if ((DAT_UnitsState.units[local_60].unitType == UT_A_ASSASSIN) &&
               (DAT_GameState.mapAndTime.playerTeams[DAT_UnitsState.units[local_60].owner] !=
                DAT_GameState.mapAndTime.playerTeams[DAT_GameSynchronyState.currentPlayerSlotID])) {
              iVar17 = DAT_UnitsState.units[local_60].assassinsMicroDistanceToEnemyUnk;
              if ((iVar17 < 0xa1) ||
                 ((UVar3 = DAT_UnitsState.units[local_60].state.generic, UVar3 == US_MELEE_ATTACK ||
                  (UVar3 == US_MELEE_ATTACK_WALL)))) {
                if ((0x78 < iVar17) &&
                   ((DAT_GameSynchronyState.currentGameMode != GM_SOLITARY ||
                    (DAT_UnitsState.units[local_60].idleCounterUnk < 0x961)))) {
                  local_2c = 0x10;
                }
                goto LAB_004ea2c6;
              }
              if ((DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) &&
                 (0x960 < DAT_UnitsState.units[local_60].idleCounterUnk)) goto LAB_004ea2c6;
            }
            else {
LAB_004ea2c6:
              if (DAT_UnitsState.units[local_60].field43_0x5a == 0) {
                DAT_RenderedUnitOwner = DAT_UnitsState.units[local_60].calculatedOwnerPlayerIndex;
              }
              else {
                DAT_RenderedUnitOwner = 9;
              }
              iVar18 = GMTotalPicturesProcessed[DAT_CurrentlyRenderedSpriteID];
              iVar31 = DAT_UnitsState.units[local_60].gfxNumber;
              iVar17 = iVar31 + -1 + iVar18;
              iVar29 = DAT_RenderMap_YOffset;
              if (DAT_TileMapState.refreshRelatedOne != 0) {
                if (bVar13) {
                  iVar29 = ((int)(char)DAT_UnitsState.units[local_60].negativeHeight -
                           (int)DAT_UnitsState.units[local_60].buildingHeight) +
                           DAT_RenderMap_YOffset;
                }
                else {
                  iVar29 = (uint)(byte)DAT_UnitsState.units[local_60].field_0x83 +
                           (int)DAT_UnitsState.units[local_60].terrainOrClimbHeight;
                }
              }
              sVar34 = DAT_UnitsState.units[local_60].orientationRelatedPositionX;
              sVar21 = DAT_UnitsState.units[local_60].orientationRelatedPositionY;
              DAT_UnitsState.units[local_60].field325_0x41c = sVar34 + -6 + DAT_RenderMap_DrawSomeX;
              sVar34 = ((short)DAT_UnitsState.units[local_60].field44_0x5c -
                       DAT_UnitsState.units[local_60].field22_0x2a) + (short)iVar26 + sVar34;
              bVar15 = DAT_UnitsState.units[local_60].negativeHeight;
              DAT_UnitsState.units[local_60].field326_0x420 =
                   (sVar21 - iVar29) + -0xc + DAT_RenderMap_DrawSomeY;
              sVar28 = (short)DAT_UnitsState.units[local_60].unknownV;
              sVar4 = DAT_UnitsState.units[local_60].field61_0x84;
              sVar5 = DAT_UnitsState.units[local_60].buildingHeight;
              DAT_UnitsState.units[local_60].drawX = sVar34;
              sVar21 = (((sVar4 - sVar5) - (short)iVar29) - sVar28) + (short)DAT_RenderMap_DrawSomeY
                       + (short)(char)bVar15 + sVar21;
              sVar4 = DAT_GMImageHeaders.imh[iVar18 + iVar31 + -1].width;
              DAT_UnitsState.units[local_60].drawY = sVar21;
              DAT_UnitsState.units[local_60].drawWidth = sVar4;
              if (bVar15 == 0) {
                sVar28 = DAT_GMImageHeaders.imh[iVar18 + iVar31 + -1].height;
              }
              else {
                sVar28 = (sVar28 - (char)bVar15) + 8;
              }
              iVar26 = DAT_UnitsState.units[local_60].vanish;
              DAT_UnitsState.units[local_60].drawHeight1 = sVar28;
              if (iVar26 == 0) {
                iVar26 = DAT_UnitsState.units[local_60].field46_0x64;
                if (iVar26 == 1) {
LAB_004ea49b:
                  iVar26 = 1;
                }
                else if (iVar26 == 2) {
                  iVar26 = 0;
                }
                else {
                  if (((DAT_TileMapState.MiscDisplayLayer[iVar30] & 0x10) == 0) ||
                     (DAT_UnitsState.units[local_60].field46_0x64 == -1)) {
                    if ((DAT_00ed3148 & 0x400) == 0) {
                      if ((DAT_UnitsState.units[local_60].unitType == UT_A_ASSASSIN) &&
                         (iVar26 = DAT_UnitsState.units[local_60].imageID2, iVar26 != 0)) {
                        sVar28 = DAT_UnitsState.units[local_60].field62_0x86;
                        if (sVar28 < 0) {
                          local_c = 0;
                        }
                        else {
                          local_c = (uint)sVar28;
                        }
                        iVar31 = (0x20 - local_2c) / 3;
                        UI::Rendering::TextureRenderCore::renderUnitAnimationWithBlendingUnk
                                  (&DAT_TextureRenderCoreObject,(int)sVar34,
                                   (int)DAT_UnitsState.units[local_60].field62_0x86 + (int)sVar21,
                                   (int)sVar4,
                                   (int)DAT_UnitsState.units[local_60].drawHeight1 - local_c,
                                   (byte *)(DAT_GMImageOffsets[iVar26 + -1 + iVar18] +
                                           (int)DAT_TextureRenderCoreObject.gmProcessedImageData),
                                   (0x10 - iVar31) * 2);
                        sVar34 = DAT_UnitsState.units[local_60].drawYOffset;
                        if (sVar34 != 0) {
                          sVar21 = DAT_UnitsState.units[local_60].field62_0x86;
                          if (sVar21 < 0) {
                            iVar26 = 0;
                          }
                          else {
                            iVar26 = (int)sVar21;
                          }
                          UI::Rendering::TextureRenderCore::renderUnitAnimationWithBlendingUnk
                                    (&DAT_TextureRenderCoreObject,
                                     (int)DAT_UnitsState.units[local_60].drawX,
                                     (int)sVar21 + (int)DAT_UnitsState.units[local_60].drawY,
                                     (int)DAT_UnitsState.units[local_60].drawWidth,
                                     DAT_UnitsState.units[local_60].drawHeight1 - iVar26,
                                     (byte *)(DAT_GMImageOffsets
                                              [GMTotalPicturesProcessed
                                               [DAT_CurrentlyRenderedSpriteID] + -1 + (int)sVar34] +
                                             (int)DAT_TextureRenderCoreObject.gmProcessedImageData),
                                     0x20 - iVar31);
                        }
                      }
                      uVar8 = *DAT_ViewportRenderState.viewportState.ptrColor;
                      *DAT_ViewportRenderState.viewportState.ptrColor = COL_MAGENTA.shortValue;
                      bVar15 = DAT_UnitsState.units[local_60].disappearFadeAlphaCountdown;
                      if (bVar15 == 0) {
                        if (DAT_UnitsState.units[local_60].graphicSize == 4) {
                          renderAssassinClimbingOverlay(&DAT_ViewportRenderState,local_60);
                        }
                        sVar34 = DAT_UnitsState.units[local_60].field62_0x86;
                        if (sVar34 < 0) {
                          iVar26 = 0;
                        }
                        else {
                          iVar26 = (int)sVar34;
                        }
                        UI::Rendering::TextureRenderCore::renderUnitAnimationUnk
                                  (&DAT_TextureRenderCoreObject,
                                   (int)DAT_UnitsState.units[local_60].drawX,
                                   (int)sVar34 + (int)DAT_UnitsState.units[local_60].drawY,
                                   (int)DAT_UnitsState.units[local_60].drawWidth,
                                   DAT_UnitsState.units[local_60].drawHeight1 - iVar26,
                                   (byte *)(DAT_GMImageOffsets[iVar17] +
                                           (int)DAT_TextureRenderCoreObject.gmProcessedImageData));
                        sVar34 = DAT_UnitsState.units[local_60].graphicSize;
                        if ((sVar34 != 4) && (1 < sVar34)) {
                          DAT_CurrentlyRenderedSpriteID =
                               (GmIDInt)DAT_UnitsState.units[local_60].gmIDUnk;
                          DAT_RenderedUnitOwner =
                               (uint)DAT_UnitsState.units[local_60].displayColorPlayerID;
                          iVar26 = DAT_UnitsState.units[local_60].imageIDUnk;
                          if (0 < iVar26) {
                            sVar34 = DAT_UnitsState.units[local_60].field63_0x88;
                            if (sVar34 < 0) {
                              iVar17 = 0;
                            }
                            else {
                              iVar17 = (int)sVar34;
                            }
                            UI::Rendering::TextureRenderCore::renderUnitAnimationUnk
                                      (&DAT_TextureRenderCoreObject,
                                       (int)DAT_UnitsState.units[local_60].drawX,
                                       (int)sVar34 + (int)DAT_UnitsState.units[local_60].drawY,
                                       (int)DAT_UnitsState.units[local_60].drawWidth,
                                       DAT_UnitsState.units[local_60].drawHeight1 - iVar17,
                                       (byte *)(DAT_GMImageSizes
                                                [GMTotalPicturesProcessed
                                                 [DAT_CurrentlyRenderedSpriteID] + iVar26 + 0x1c51f]
                                               + (int)DAT_TextureRenderCoreObject.
                                                      gmProcessedImageData));
                          }
                        }
                        if (2 < DAT_UnitsState.units[local_60].graphicSize) {
                          iVar26 = DAT_UnitsState.units[local_60].imageID2;
                          if (0 < iVar26) {
                            sVar34 = DAT_UnitsState.units[local_60].drawYOffset;
                            if (sVar34 < 0) {
                              iVar17 = 0;
                            }
                            else {
                              iVar17 = (int)sVar34;
                            }
                            UI::Rendering::TextureRenderCore::renderUnitAnimationUnk
                                      (&DAT_TextureRenderCoreObject,
                                       (int)DAT_UnitsState.units[local_60].drawX,
                                       (int)sVar34 + (int)DAT_UnitsState.units[local_60].drawY,
                                       (int)DAT_UnitsState.units[local_60].drawWidth,
                                       DAT_UnitsState.units[local_60].drawHeight1 - iVar17,
                                       (byte *)(DAT_GMImageSizes
                                                [GMTotalPicturesProcessed
                                                 [DAT_CurrentlyRenderedSpriteID] + iVar26 + 0x1c51f]
                                               + (int)DAT_TextureRenderCoreObject.
                                                      gmProcessedImageData));
                          }
                          if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
                            UVar6 = DAT_UnitsState.units[local_60].unitType;
                            if ((UVar6 == UT_S_TOWER) && (DAT_UnitsState.units[local_60].dying == 0)
                               ) {
                              iVar26 = (int)DAT_UnitsState.units[local_60].drawX;
                              iVar17 = (int)DAT_UnitsState.units[local_60].drawY;
                              switch(DAT_UnitsState.units[local_60].
                                     facingDirectionMapOrientationCorrected) {
                              case 0:
                                iVar26 = iVar26 + 0x22;
                                break;
                              case 1:
                                iVar26 = iVar26 + 0x2f;
                                iVar17 = iVar17 + -0xc;
                                break;
                              case 2:
                                iVar26 = iVar26 + 0x4b;
                                iVar17 = iVar17 + -0x13;
                                break;
                              case 3:
                                iVar26 = iVar26 + 0x65;
                                iVar17 = iVar17 + -10;
                                break;
                              case 4:
                                iVar26 = iVar26 + 0x70;
                                iVar17 = iVar17 + 2;
                                break;
                              case 5:
                                iVar26 = iVar26 + 100;
                                iVar17 = iVar17 + 0x14;
                                break;
                              case 6:
                                iVar26 = iVar26 + 0x46;
                                iVar17 = iVar17 + 0x13;
                                break;
                              case 7:
                                iVar26 = iVar26 + 0x2c;
                                iVar17 = iVar17 + 0x17;
                              }
                            }
                            else {
                              if ((UVar6 != UT_S_BATTERINGRAM) ||
                                 (DAT_UnitsState.units[local_60].dying != 0)) goto LAB_004eadfa;
                              iVar26 = (int)DAT_UnitsState.units[local_60].drawX;
                              iVar17 = (int)DAT_UnitsState.units[local_60].drawY;
                              switch(DAT_UnitsState.units[local_60].
                                     facingDirectionMapOrientationCorrected) {
                              case 0:
                              case 1:
                                iVar26 = iVar26 + 0x2c;
                                iVar17 = iVar17 + -0x14;
                                break;
                              case 2:
                                iVar26 = iVar26 + 0x31;
                                iVar17 = iVar17 + -0x11;
                                break;
                              case 3:
                                iVar26 = iVar26 + 0x29;
                                iVar17 = iVar17 + -0xf;
                                break;
                              case 4:
                                iVar26 = iVar26 + 0x22;
                                iVar17 = iVar17 + -0x11;
                                break;
                              case 5:
                              case 6:
                                iVar26 = iVar26 + 0x20;
                                iVar17 = iVar17 + -0x14;
                                break;
                              case 7:
                                iVar26 = iVar26 + 0x28;
                                iVar17 = iVar17 + -0x17;
                              }
                            }
                            DAT_RenderedUnitOwner = (uint)DAT_UnitsState.units[local_60].owner;
                            DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
                            uVar36 = DAT_UnitsState.units[local_60].fixedRng +
                                     DAT_GameState.mapAndTime.totalGameTicksUnk & 0x8000003f;
                            if ((int)uVar36 < 0) {
                              uVar36 = (uVar36 - 1 | 0xffffffc0) + 1;
                            }
                            UI::Rendering::TextureRenderCore::renderGM
                                      (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,
                                       (int)uVar36 / 2 + 1,iVar26,iVar17);
                          }
                        }
LAB_004eadfa:
                        if (*DAT_ViewportRenderState.viewportState.ptrColor ==
                            COL_MAGENTA.shortValue) {
                          *DAT_ViewportRenderState.viewportState.ptrColor = uVar8;
                        }
                        else {
                          DAT_ViewportRenderState.viewportState.mouseRayUnitID = local_60;
                          DAT_ViewportRenderState.viewportState.mouseRayBuildingID = 0;
                        }
                      }
                      else {
                        UI::Rendering::TextureRenderCore::renderUnitAnimationWithBlendingUnk
                                  (&DAT_TextureRenderCoreObject,
                                   (int)DAT_UnitsState.units[local_60].drawX,
                                   (int)DAT_UnitsState.units[local_60].drawY,
                                   (int)DAT_UnitsState.units[local_60].drawWidth,
                                   (int)DAT_UnitsState.units[local_60].drawHeight1,
                                   (byte *)(DAT_GMImageOffsets[iVar17] +
                                           (int)DAT_TextureRenderCoreObject.gmProcessedImageData),
                                   (int)(char)bVar15);
                        if (*DAT_ViewportRenderState.viewportState.ptrColor ==
                            COL_MAGENTA.shortValue) {
                          *DAT_ViewportRenderState.viewportState.ptrColor = uVar8;
                        }
                        else {
                          DAT_ViewportRenderState.viewportState.mouseRayUnitID = local_60;
                          DAT_ViewportRenderState.viewportState.mouseRayBuildingID = 0;
                        }
                      }
                      if (((DAT_UnitsState.units[local_60].isSelected != 0) &&
                          (DAT_UnitsState.units[local_60].usingTeleport == 0)) &&
                         (DAT_UnitsState.units[local_60].disappearFadeAlphaCountdown == 0)) {
                        iVar26 = (DAT_UnitsState.units[local_60].drawWidth + -0x16) / 2;
                        if (DAT_UnitsState.units[local_60].unitType == UT_LORD) {
                          sVar34 = DAT_UnitsState.units[local_60].maxHealthRatingLord;
                          if (sVar34 == 0) {
                            iVar17 = DAT_UnitsState.units[local_60].someDrawYOffset + -6 +
                                     (int)DAT_UnitsState.units[local_60].drawY;
                            iVar31 = DAT_UnitsState.units[local_60].drawX + iVar26;
                            iVar18 = DAT_UnitsState.units[local_60].healthbar + 0x11;
                          }
                          else {
                            iVar17 = DAT_UnitsState.units[local_60].someDrawYOffset + -8 +
                                     (int)DAT_UnitsState.units[local_60].drawY;
                            iVar31 = DAT_UnitsState.units[local_60].drawX + iVar26;
                            iVar18 = DAT_UnitsState.units[local_60].healthbar + 0xe4 + sVar34 * 0xb;
                          }
                        }
                        else {
                          iVar17 = DAT_GameState.playerDataArray
                                   [DAT_UnitsState.units[local_60].owner].fearFactorLevel;
                          if (iVar17 == 0) {
                            iVar17 = DAT_UnitsState.units[local_60].someDrawYOffset + -6 +
                                     (int)DAT_UnitsState.units[local_60].drawY;
                            iVar31 = DAT_UnitsState.units[local_60].drawX + iVar26;
                            iVar18 = DAT_UnitsState.units[local_60].healthbar + 0x11;
                          }
                          else {
                            if (iVar17 < 1) {
                              iVar18 = iVar17 * -0xb + 0xad;
                            }
                            else {
                              iVar18 = iVar17 * 0xb + 0x76;
                            }
                            iVar17 = DAT_UnitsState.units[local_60].someDrawYOffset + -8 +
                                     (int)DAT_UnitsState.units[local_60].drawY;
                            iVar31 = DAT_UnitsState.units[local_60].drawX + iVar26;
                            iVar18 = DAT_UnitsState.units[local_60].healthbar + iVar18;
                          }
                        }
                        UI::Rendering::TextureRenderCore::renderGM
                                  (&DAT_TextureRenderCoreObject,GM_FLOATS,iVar18,iVar31,iVar17);
                        if (((DAT_UnitsState.units[local_60].unitType == UT_A_ASSASSIN) &&
                            (DAT_GameState.mapAndTime.playerTeams
                             [DAT_UnitsState.units[local_60].owner] ==
                             DAT_GameState.mapAndTime.playerTeams
                             [DAT_GameSynchronyState.currentPlayerSlotID])) &&
                           ((DAT_UnitsState.units[local_60].assassinsMicroDistanceToEnemyUnk < 0xa1
                            || ((UVar3 = DAT_UnitsState.units[local_60].state.generic,
                                UVar3 == US_MELEE_ATTACK || (UVar3 == US_MELEE_ATTACK_WALL)))))) {
                          UI::Rendering::TextureRenderCore::renderGMWithBlending
                                    (&DAT_TextureRenderCoreObject,GID_INTERFACE_ICONS_2,0x1bf,
                                     DAT_UnitsState.units[local_60].drawX + 2 + iVar26,
                                     DAT_UnitsState.units[local_60].someDrawYOffset + -0x1b +
                                     (int)DAT_UnitsState.units[local_60].drawY,0x10);
                        }
                      }
                      if ((local_60 != 0) &&
                         (sVar34 = DAT_UnitsState.units[local_60].field49_0x6e, sVar34 != 0)) {
                        UI::Rendering::TextureRenderCore::renderGMWithAlphaMask
                                  (&DAT_TextureRenderCoreObject,GID_FLOATS_NEW,sVar34 + 0xd4,
                                   (int)DAT_UnitsState.units[local_60].drawX,
                                   DAT_UnitsState.units[local_60].someDrawYOffset + -0x36 +
                                   (int)DAT_UnitsState.units[local_60].drawY,GID_FLOATS_NEW,
                                   sVar34 + 0xdc,0);
                        DAT_UnitsState.units[local_60].field49_0x6e = 0;
                      }
                      sVar34 = DAT_UnitsState.units[local_60].field48_0x6c;
                      if (sVar34 == 1) {
                        iVar17 = DAT_TileMapState.field161_0x5549c0 + 0x30;
                        iVar18 = DAT_UnitsState.units[local_60].someDrawYOffset + -0x46 +
                                 (int)DAT_UnitsState.units[local_60].drawY;
                        iVar26 = DAT_UnitsState.units[local_60].field22_0x2a + -0x35 +
                                 (int)DAT_UnitsState.units[local_60].drawX;
                        iVar31 = DAT_TileMapState.field161_0x5549c0 + 0x20;
                      }
                      else if (sVar34 == 2) {
                        iVar26 = 0;
                        iVar18 = 0;
                        switch(DAT_UnitsState.units[local_60].unitType) {
                        case UT_S_CATAPULT:
                          iVar26 = 0x29;
                          iVar18 = 0x3a;
                          break;
                        case UT_S_TREBUCHET:
                        case UT_S_TOWER:
                          iVar26 = 0x4f;
                          iVar18 = 0x38;
                          break;
                        case UT_S_MANGONEL:
                          iVar26 = 0x2b;
                          iVar18 = 0x23;
                          break;
                        case UT_S_BATTERINGRAM:
                          iVar26 = 0x24;
                          iVar18 = 0x3d;
                          break;
                        case UT_S_SHIELD:
                          iVar26 = -3;
                          iVar18 = 0x3c;
                          break;
                        case UT_S_BALLISTA:
                        case UT_S_FBALLISTA:
                          iVar18 = 0x24;
                          iVar26 = 0x13;
                        }
                        iVar17 = DAT_TileMapState.field161_0x5549c0 + 0x84;
                        iVar18 = (DAT_UnitsState.units[local_60].someDrawYOffset - iVar18) +
                                 (int)DAT_UnitsState.units[local_60].drawY;
                        iVar26 = DAT_UnitsState.units[local_60].drawX + iVar26;
                        iVar31 = DAT_TileMapState.field161_0x5549c0 + 0x74;
                      }
                      else {
                        if (sVar34 != 3) goto LAB_004eb1be;
                        iVar18 = 0;
                        iVar26 = 0;
                        switch(DAT_UnitsState.units[local_60].unitType) {
                        case UT_S_CATAPULT:
                          iVar26 = 0x29;
                          iVar18 = 0x3a;
                          break;
                        case UT_S_TREBUCHET:
                        case UT_S_TOWER:
                          iVar26 = 0x4f;
                          iVar18 = 0x38;
                          break;
                        case UT_S_MANGONEL:
                          iVar26 = 0x2b;
                          iVar18 = 0x23;
                          break;
                        case UT_S_BATTERINGRAM:
                          iVar26 = 0x24;
                          iVar18 = 0x3d;
                          break;
                        case UT_S_SHIELD:
                          iVar26 = -3;
                          iVar18 = 0x3c;
                          break;
                        case UT_S_BALLISTA:
                        case UT_S_FBALLISTA:
                          iVar18 = 0x24;
                          iVar26 = 0x13;
                        }
                        iVar17 = DAT_TileMapState.field161_0x5549c0 + 0xa4;
                        iVar18 = (DAT_UnitsState.units[local_60].someDrawYOffset - iVar18) +
                                 (int)DAT_UnitsState.units[local_60].drawY;
                        iVar26 = DAT_UnitsState.units[local_60].drawX + iVar26;
                        iVar31 = DAT_TileMapState.field161_0x5549c0 + 0x94;
                      }
                      UI::Rendering::TextureRenderCore::renderGMWithAlphaMask
                                (&DAT_TextureRenderCoreObject,GID_FLOATS_NEW,iVar31,iVar26,iVar18,
                                 GID_FLOATS_NEW,iVar17,0);
                      DAT_UnitsState.units[local_60].field48_0x6c = 0;
                      goto LAB_004eb1be;
                    }
                    if ((DAT_BuildingsState.buildings[local_54].buildingType != BT_TOWER2) ||
                       ((sVar28 = DAT_UnitsState.units[local_60].
                                  facingDirectionMapOrientationCorrected, sVar28 != 2 &&
                        (sVar28 != 6)))) goto LAB_004ea49b;
                    if ((DAT_UnitsState.units[local_60].unitType == UT_A_ASSASSIN) &&
                       (iVar26 = DAT_UnitsState.units[local_60].imageID2, iVar26 != 0)) {
                      sVar28 = DAT_UnitsState.units[local_60].field62_0x86;
                      if (sVar28 < 0) {
                        local_14 = 0;
                      }
                      else {
                        local_14 = (int)sVar28;
                      }
                      iVar31 = (0x20 - local_2c) / 3;
                      UI::Rendering::TextureRenderCore::renderUnitAnimationWithBlendingUnk
                                (&DAT_TextureRenderCoreObject,(int)sVar34,
                                 (int)DAT_UnitsState.units[local_60].field62_0x86 + (int)sVar21,
                                 (int)sVar4,DAT_UnitsState.units[local_60].drawHeight1 - local_14,
                                 (byte *)(DAT_GMImageOffsets[iVar26 + -1 + iVar18] +
                                         (int)DAT_TextureRenderCoreObject.gmProcessedImageData),
                                 (0x10 - iVar31) * 2);
                      sVar34 = DAT_UnitsState.units[local_60].drawYOffset;
                      if (sVar34 != 0) {
                        sVar21 = DAT_UnitsState.units[local_60].field62_0x86;
                        if (sVar21 < 0) {
                          iVar26 = 0;
                        }
                        else {
                          iVar26 = (int)sVar21;
                        }
                        UI::Rendering::TextureRenderCore::renderUnitAnimationWithBlendingUnk
                                  (&DAT_TextureRenderCoreObject,
                                   (int)DAT_UnitsState.units[local_60].drawX,
                                   (int)sVar21 + (int)DAT_UnitsState.units[local_60].drawY,
                                   (int)DAT_UnitsState.units[local_60].drawWidth,
                                   DAT_UnitsState.units[local_60].drawHeight1 - iVar26,
                                   (byte *)(DAT_GMImageOffsets
                                            [GMTotalPicturesProcessed[DAT_CurrentlyRenderedSpriteID]
                                             + -1 + (int)sVar34] +
                                           (int)DAT_TextureRenderCoreObject.gmProcessedImageData),
                                   0x20 - iVar31);
                      }
                    }
                    uVar8 = *DAT_ViewportRenderState.viewportState.ptrColor;
                    *DAT_ViewportRenderState.viewportState.ptrColor = COL_MAGENTA.shortValue;
                    sVar34 = DAT_UnitsState.units[local_60].field62_0x86;
                    if (local_2c == 0) {
                      if (sVar34 < 0) {
                        iVar26 = 0;
                      }
                      else {
                        iVar26 = (int)sVar34;
                      }
                      UI::Rendering::TextureRenderCore::renderUnitAnimationUnk
                                (&DAT_TextureRenderCoreObject,
                                 (int)DAT_UnitsState.units[local_60].drawX,
                                 (int)sVar34 + (int)DAT_UnitsState.units[local_60].drawY,
                                 (int)DAT_UnitsState.units[local_60].drawWidth,
                                 DAT_UnitsState.units[local_60].drawHeight1 - iVar26,
                                 (byte *)(DAT_GMImageOffsets[iVar17] +
                                         (int)DAT_TextureRenderCoreObject.gmProcessedImageData));
                    }
                    else {
                      if (sVar34 < 0) {
                        iVar26 = 0;
                      }
                      else {
                        iVar26 = (int)sVar34;
                      }
                      UI::Rendering::TextureRenderCore::renderUnitAnimationWithBlendingUnk
                                (&DAT_TextureRenderCoreObject,
                                 (int)DAT_UnitsState.units[local_60].drawX,
                                 (int)sVar34 + (int)DAT_UnitsState.units[local_60].drawY,
                                 (int)DAT_UnitsState.units[local_60].drawWidth,
                                 DAT_UnitsState.units[local_60].drawHeight1 - iVar26,
                                 (byte *)(DAT_GMImageOffsets[iVar17] +
                                         (int)DAT_TextureRenderCoreObject.gmProcessedImageData),
                                 local_2c);
                    }
                    sVar34 = DAT_UnitsState.units[local_60].graphicSize;
                    if ((sVar34 != 4) && (1 < sVar34)) {
                      DAT_CurrentlyRenderedSpriteID =
                           (GmIDInt)DAT_UnitsState.units[local_60].gmIDUnk;
                      DAT_RenderedUnitOwner =
                           (uint)DAT_UnitsState.units[local_60].displayColorPlayerID;
                      iVar26 = DAT_UnitsState.units[local_60].imageIDUnk;
                      if (0 < iVar26) {
                        sVar34 = DAT_UnitsState.units[local_60].field63_0x88;
                        if (sVar34 < 0) {
                          iVar17 = 0;
                        }
                        else {
                          iVar17 = (int)sVar34;
                        }
                        UI::Rendering::TextureRenderCore::renderUnitAnimationUnk
                                  (&DAT_TextureRenderCoreObject,
                                   (int)DAT_UnitsState.units[local_60].drawX,
                                   (int)sVar34 + (int)DAT_UnitsState.units[local_60].drawY,
                                   (int)DAT_UnitsState.units[local_60].drawWidth,
                                   DAT_UnitsState.units[local_60].drawHeight1 - iVar17,
                                   (byte *)(DAT_GMImageSizes
                                            [GMTotalPicturesProcessed[DAT_CurrentlyRenderedSpriteID]
                                             + iVar26 + 0x1c51f] +
                                           (int)DAT_TextureRenderCoreObject.gmProcessedImageData));
                      }
                    }
                    if (2 < DAT_UnitsState.units[local_60].graphicSize) {
                      iVar26 = DAT_UnitsState.units[local_60].imageID2;
                      if (0 < iVar26) {
                        sVar34 = DAT_UnitsState.units[local_60].drawYOffset;
                        if (sVar34 < 0) {
                          iVar17 = 0;
                        }
                        else {
                          iVar17 = (int)sVar34;
                        }
                        UI::Rendering::TextureRenderCore::renderUnitAnimationUnk
                                  (&DAT_TextureRenderCoreObject,
                                   (int)DAT_UnitsState.units[local_60].drawX,
                                   (int)sVar34 + (int)DAT_UnitsState.units[local_60].drawY,
                                   (int)DAT_UnitsState.units[local_60].drawWidth,
                                   DAT_UnitsState.units[local_60].drawHeight1 - iVar17,
                                   (byte *)(DAT_GMImageSizes
                                            [GMTotalPicturesProcessed[DAT_CurrentlyRenderedSpriteID]
                                             + iVar26 + 0x1c51f] +
                                           (int)DAT_TextureRenderCoreObject.gmProcessedImageData));
                      }
                      if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
                        UVar6 = DAT_UnitsState.units[local_60].unitType;
                        if ((UVar6 == UT_S_TOWER) && (DAT_UnitsState.units[local_60].dying == 0)) {
                          iVar26 = (int)DAT_UnitsState.units[local_60].drawX;
                          iVar17 = (int)DAT_UnitsState.units[local_60].drawY;
                          switch(DAT_UnitsState.units[local_60].
                                 facingDirectionMapOrientationCorrected) {
                          case 0:
                            iVar26 = iVar26 + 0x22;
                            break;
                          case 1:
                            iVar26 = iVar26 + 0x2f;
                            iVar17 = iVar17 + -0xc;
                            break;
                          case 2:
                            iVar26 = iVar26 + 0x4b;
                            iVar17 = iVar17 + -0x13;
                            break;
                          case 3:
                            iVar26 = iVar26 + 0x65;
                            iVar17 = iVar17 + -10;
                            break;
                          case 4:
                            iVar26 = iVar26 + 0x70;
                            iVar17 = iVar17 + 2;
                            break;
                          case 5:
                            iVar26 = iVar26 + 100;
                            iVar17 = iVar17 + 0x14;
                            break;
                          case 6:
                            iVar26 = iVar26 + 0x46;
                            iVar17 = iVar17 + 0x13;
                            break;
                          case 7:
                            iVar26 = iVar26 + 0x2c;
                            iVar17 = iVar17 + 0x17;
                          }
                        }
                        else {
                          if ((UVar6 != UT_S_BATTERINGRAM) ||
                             (DAT_UnitsState.units[local_60].dying != 0)) goto LAB_004ea966;
                          iVar26 = (int)DAT_UnitsState.units[local_60].drawX;
                          iVar17 = (int)DAT_UnitsState.units[local_60].drawY;
                          switch(DAT_UnitsState.units[local_60].
                                 facingDirectionMapOrientationCorrected) {
                          case 0:
                          case 1:
                            iVar26 = iVar26 + 0x2c;
                            iVar17 = iVar17 + -0x14;
                            break;
                          case 2:
                            iVar26 = iVar26 + 0x31;
                            iVar17 = iVar17 + -0x11;
                            break;
                          case 3:
                            iVar26 = iVar26 + 0x29;
                            iVar17 = iVar17 + -0xf;
                            break;
                          case 4:
                            iVar26 = iVar26 + 0x22;
                            iVar17 = iVar17 + -0x11;
                            break;
                          case 5:
                          case 6:
                            iVar26 = iVar26 + 0x20;
                            iVar17 = iVar17 + -0x14;
                            break;
                          case 7:
                            iVar26 = iVar26 + 0x28;
                            iVar17 = iVar17 + -0x17;
                          }
                        }
                        DAT_RenderedUnitOwner = (uint)DAT_UnitsState.units[local_60].owner;
                        DAT_CurrentlyRenderedSpriteID = GID_ANIM_FLAG_SMALL;
                        uVar36 = DAT_UnitsState.units[local_60].fixedRng +
                                 DAT_GameState.mapAndTime.totalGameTicksUnk & 0x8000003f;
                        if ((int)uVar36 < 0) {
                          uVar36 = (uVar36 - 1 | 0xffffffc0) + 1;
                        }
                        UI::Rendering::TextureRenderCore::renderGM
                                  (&DAT_TextureRenderCoreObject,GM_ANIM_FLAG_SMALL,
                                   (int)uVar36 / 2 + 1,iVar26,iVar17);
                      }
                    }
LAB_004ea966:
                    if (*DAT_ViewportRenderState.viewportState.ptrColor == COL_MAGENTA.shortValue) {
                      *DAT_ViewportRenderState.viewportState.ptrColor = uVar8;
                    }
                    else {
                      DAT_ViewportRenderState.viewportState.mouseRayUnitID = local_60;
                      DAT_ViewportRenderState.viewportState.mouseRayBuildingID = 0;
                    }
                    goto LAB_004eb1be;
                  }
                  iVar26 = 0;
                }
                scheduleUnitForBatchedRendering
                          (&DAT_ViewportRenderState,local_60,(int)sVar34,(int)sVar21,(int)sVar4,
                           (int)DAT_UnitsState.units[local_60].drawHeight1,
                           DAT_GMImageOffsets[iVar17] +
                           (int)DAT_TextureRenderCoreObject.gmProcessedImageData,iVar26);
              }
              else if (iVar26 != 1) {
                if (local_2c == 0) {
                  UI::Rendering::TextureRenderCore::renderUnitAnimationUnk
                            (&DAT_TextureRenderCoreObject,(int)sVar34,(int)sVar21,(int)sVar4,
                             (int)DAT_UnitsState.units[local_60].drawHeight1,
                             (byte *)(DAT_GMImageOffsets[iVar17] +
                                     (int)DAT_TextureRenderCoreObject.gmProcessedImageData));
                }
                else {
                  UI::Rendering::TextureRenderCore::renderUnitAnimationWithBlendingUnk
                            (&DAT_TextureRenderCoreObject,(int)sVar34,(int)sVar21,(int)sVar4,
                             (int)DAT_UnitsState.units[local_60].drawHeight1,
                             (byte *)(DAT_GMImageOffsets[iVar17] +
                                     (int)DAT_TextureRenderCoreObject.gmProcessedImageData),local_2c
                            );
                }
                iVar26 = DAT_UnitsState.units[local_60].vanish;
                if (1 < iVar26) {
                  DAT_UnitsState.units[local_60].vanish = iVar26 + -1;
                }
              }
            }
LAB_004eb1be:
            local_60 = (int)(short)DAT_UnitsState.units[local_60].nextUnitOnTheSameTile;
            if ((DAT_GameSynchronyState.syncStatus != 0) || (local_60 < 1)) break;
          }
        }
                    /* ------ END RENDER UNITS ------ */
        local_24 = 0;
        iVar26 = DAT_RenderMap_YOffset;
        if (local_58 != 0) {
          do {
            local_24 = local_24 + 1;
            if ((9 < local_24) || (DAT_EntityState.entityArray[local_58].logicalState == 0)) break;
            if (DAT_EntityState.entityArray[local_58].graphicType2 == 0) goto LAB_004eb439;
            DAT_CurrentlyRenderedSpriteID = (GmIDInt)DAT_EntityState.entityArray[local_58].gmID;
            if ((DAT_CurrentlyRenderedSpriteID == GID_BODY_FIRE) ||
               (DAT_CurrentlyRenderedSpriteID == GID_BODY_FIRE_2)) {
              local_8 = local_8 + 1;
              if ((DAT_EntityState.entityArray[local_58].fireIntensity == 0) && (0x4f < local_8)) {
                if (local_8 < 200) {
                  bVar15 = (byte)DAT_EntityState.entityArray[local_58].rng_1 & 1;
                }
                else {
                  bVar15 = (byte)DAT_EntityState.entityArray[local_58].rng_1 & 3;
                }
                if (bVar15 != 0) break;
              }
              Audio::SFX::SFXState::notifyAmbientSoundEvent(&DAT_SFXState,5);
              iVar26 = DAT_RenderMap_YOffset;
            }
            DAT_RenderedUnitOwner = DAT_EntityState.entityArray[local_58].colorUnk;
            bVar11 = false;
            iVar17 = (int)DAT_EntityState.entityArray[local_58].height;
            switch(DAT_CurrentlyRenderedSpriteID) {
            case GID_ANIM_FLAGS:
            case GID_ANIM_CRUSADER_FLAG:
              if (bVar13) goto LAB_004eb439;
            case GID_BODY_INFO:
              bVar11 = true;
switchD_004eb2c9_caseD_76:
              if ((DAT_TileMapState.refreshRelatedOne == 0) || (bVar13)) {
                iVar17 = iVar26;
              }
              if (!bVar11) goto switchD_004eb2c9_caseD_4d;
              break;
            default:
              goto switchD_004eb2c9_caseD_4d;
            case GID_BODY_FIRE:
            case GID_BODY_DISEASE:
            case GID_BLAST_3:
            case GID_BODY_FIRE_2:
              goto switchD_004eb2c9_caseD_76;
            case GID_BODY_MISSILE_COW:
              if ((DAT_EntityState.entityArray[local_58].someCounter_OR_hitGround != 0) &&
                 ((DAT_TileMapState.refreshRelatedOne == 0 || (bVar13)))) {
                iVar17 = iVar26;
              }
              goto switchD_004eb2c9_caseD_4d;
            case GID_BODY_BRAZIER:
              iVar18 = iVar17 + 4 + (iVar26 - (uint)DAT_TileMapState.HeightLayer[iVar30]);
              if (DAT_TileMapState.refreshRelatedOne == 0) {
                iVar17 = iVar26;
                if (DAT_TileMapState.BuildingLayer[iVar30] != 0) {
                  iVar17 = iVar26 + 0x14;
                }
              }
              else {
                iVar17 = iVar26;
                if ((!bVar13) && (iVar17 = iVar18, DAT_TileMapState.BuildingLayer[iVar30] != 0)) {
                  iVar17 = iVar18 + -10;
                }
              }
              break;
            case GID_ANIM_HEADS:
              iVar17 = iVar17 + 7 + (iVar26 - (uint)DAT_TileMapState.HeightLayer[iVar30]);
              uVar36 = DAT_TileMapState.LogicLayer[iVar30] & 0x400000;
              if (uVar36 != 0) {
                iVar17 = iVar17 + 0x12;
              }
              if (DAT_TileMapState.refreshRelatedOne == 0) {
                iVar17 = iVar26 + 0x14;
                if (DAT_TileMapState.BuildingLayer[iVar30] == 0) {
                  iVar17 = iVar26;
                }
                if (uVar36 != 0) {
                  iVar17 = iVar17 + 0x12;
                }
              }
              else if (bVar13) goto LAB_004eb439;
            }
            if ((DAT_EntityState.entityArray[local_58].field83_0xc0 == 0) ||
               (DAT_TextureRenderCoreObject.isZoom2 == 0)) {
              sVar34 = DAT_EntityState.entityArray[local_58].unkMinusOne;
              if (sVar34 < 0) {
                UI::Rendering::TextureRenderCore::renderGMWithAlphaMask
                          (&DAT_TextureRenderCoreObject,DAT_CurrentlyRenderedSpriteID,
                           DAT_EntityState.entityArray[local_58].graphicType2,
                           ((int)DAT_EntityState.entityArray[local_58].x1 -
                           (int)DAT_EntityState.entityArray[local_58].originX) +
                           DAT_RenderMap_DrawSomeX,
                           (((int)DAT_EntityState.entityArray[local_58].y1 -
                            (int)DAT_EntityState.entityArray[local_58].originY) - iVar17) +
                           DAT_RenderMap_DrawSomeY,DAT_CurrentlyRenderedSpriteID,
                           (int)DAT_EntityState.entityArray[local_58].imageID,-1 - sVar34);
                iVar26 = DAT_RenderMap_YOffset;
              }
              else {
                iVar26 = (int)DAT_EntityState.entityArray[local_58].originY;
                if (sVar34 == 0) {
                  UI::Rendering::TextureRenderCore::renderGM
                            (&DAT_TextureRenderCoreObject,DAT_CurrentlyRenderedSpriteID,
                             DAT_EntityState.entityArray[local_58].graphicType2,
                             ((int)DAT_EntityState.entityArray[local_58].x1 -
                             (int)DAT_EntityState.entityArray[local_58].originX) +
                             DAT_RenderMap_DrawSomeX,
                             ((DAT_EntityState.entityArray[local_58].y1 - iVar26) - iVar17) +
                             DAT_RenderMap_DrawSomeY);
                  iVar26 = DAT_RenderMap_YOffset;
                }
                else {
                  UI::Rendering::TextureRenderCore::renderGMWithBlending
                            (&DAT_TextureRenderCoreObject,DAT_CurrentlyRenderedSpriteID,
                             DAT_EntityState.entityArray[local_58].graphicType2,
                             ((int)DAT_EntityState.entityArray[local_58].x1 -
                             (int)DAT_EntityState.entityArray[local_58].originX) +
                             DAT_RenderMap_DrawSomeX,
                             ((DAT_EntityState.entityArray[local_58].y1 - iVar26) - iVar17) +
                             DAT_RenderMap_DrawSomeY,(int)sVar34);
                  iVar26 = DAT_RenderMap_YOffset;
                }
              }
LAB_004eb439:
              iVar17 = (int)DAT_EntityState.entityArray[local_58].nextEntityOnThisTileByID;
              if ((local_58 == iVar17) ||
                 (local_58 = iVar17, DAT_GameSynchronyState.syncStatus != 0)) break;
            }
            else {
              local_58 = (uint)DAT_EntityState.entityArray[local_58].nextEntityOnThisTileByID;
            }
            if (local_58 == 0) break;
          } while( true );
        }
        local_58 = (uint)(byte)DAT_TileMapState.EntityLayerLT25[iVar30];
        iVar26 = 0;
        if (local_58 != 0) {
          while (iVar26 = iVar26 + 1, iVar26 < 10) {
            if (DAT_EntityState.entityArray[local_58].tile != iVar30) {
              DAT_TileMapState.EntityLayerLT25[iVar30] = '\0';
              break;
            }
            if (DAT_EntityState.entityArray[local_58].logicalState == 0) break;
            iVar17 = DAT_EntityState.entityArray[local_58].graphicType2;
            if (iVar17 == 0) {
LAB_004eb7db:
              uVar36 = (uint)DAT_EntityState.entityArray[local_58].nextEntityOnThisTileByID;
              if ((local_58 == uVar36) || (DAT_GameSynchronyState.syncStatus != 0)) break;
            }
            else {
              DAT_CurrentlyRenderedSpriteID = (GmIDInt)DAT_EntityState.entityArray[local_58].gmID;
              DAT_RenderedUnitOwner = DAT_EntityState.entityArray[local_58].colorUnk;
              iVar18 = (int)DAT_EntityState.entityArray[local_58].height;
              if ((DAT_EntityState.entityArray[local_58].field83_0xc0 == 0) ||
                 (DAT_TextureRenderCoreObject.isZoom2 == 0)) {
                sVar34 = DAT_EntityState.entityArray[local_58].unkMinusOne;
                if (sVar34 < 0) {
                  UI::Rendering::TextureRenderCore::renderGMWithAlphaMask
                            (&DAT_TextureRenderCoreObject,DAT_CurrentlyRenderedSpriteID,iVar17,
                             ((int)DAT_EntityState.entityArray[local_58].x1 -
                             (int)DAT_EntityState.entityArray[local_58].originX) +
                             DAT_RenderMap_DrawSomeX,
                             (((int)DAT_EntityState.entityArray[local_58].y1 -
                              (int)DAT_EntityState.entityArray[local_58].originY) - iVar18) +
                             DAT_RenderMap_DrawSomeY,DAT_CurrentlyRenderedSpriteID,
                             (int)DAT_EntityState.entityArray[local_58].imageID,-1 - sVar34);
                }
                else {
                  iVar31 = (int)DAT_EntityState.entityArray[local_58].originY;
                  if (sVar34 == 0) {
                    UI::Rendering::TextureRenderCore::renderGM
                              (&DAT_TextureRenderCoreObject,DAT_CurrentlyRenderedSpriteID,iVar17,
                               ((int)DAT_EntityState.entityArray[local_58].x1 -
                               (int)DAT_EntityState.entityArray[local_58].originX) +
                               DAT_RenderMap_DrawSomeX,
                               ((DAT_EntityState.entityArray[local_58].y1 - iVar31) - iVar18) +
                               DAT_RenderMap_DrawSomeY);
                  }
                  else {
                    UI::Rendering::TextureRenderCore::renderGMWithBlending
                              (&DAT_TextureRenderCoreObject,DAT_CurrentlyRenderedSpriteID,iVar17,
                               ((int)DAT_EntityState.entityArray[local_58].x1 -
                               (int)DAT_EntityState.entityArray[local_58].originX) +
                               DAT_RenderMap_DrawSomeX,
                               ((DAT_EntityState.entityArray[local_58].y1 - iVar31) - iVar18) +
                               DAT_RenderMap_DrawSomeY,(int)sVar34);
                  }
                }
                sVar34 = DAT_EntityState.entityArray[local_58].field83_0xc0;
                if (sVar34 != 0) {
                  sVar21 = DAT_EntityState.entityArray[local_58].unkMinusOne;
                  EVar2 = DAT_EntityState.entityArray[local_58].entityType;
                  iVar31 = ((int)DAT_EntityState.entityArray[local_58].x1 -
                           (int)DAT_EntityState.entityArray[local_58].originX) +
                           DAT_RenderMap_DrawSomeX;
                  iVar18 = (((int)DAT_EntityState.entityArray[local_58].y1 -
                            (int)DAT_EntityState.entityArray[local_58].originY) - iVar18) +
                           DAT_RenderMap_DrawSomeY;
                  DAT_TextManagerObject.textSurfaceTarget = RT_MAP_GAME;
                  iVar17 = (int)sVar21;
                  local_c = 0;
                  if ((EVar2 == 0x2a) || (EVar2 == 0x2b)) {
                    DAT_EntityState.entityArray[local_58].unkMinusOne = sVar21 + -2;
                    DAT_TextManagerObject.field8_0x20 = 1;
                    if (EVar2 == 0x2b) {
                      local_c = 0xff;
                    }
                  }
                  if (iVar17 < 0) {
                    iVar17 = 0;
                  }
                  DAT_CurrentlyRenderedSpriteID =
                       (GmIDInt)DAT_EntityState.entityArray[local_58].field82_0xbe;
                  UI::Rendering::TextureRenderCore::renderGMWithBlending
                            (&DAT_TextureRenderCoreObject,DAT_CurrentlyRenderedSpriteID,(int)sVar34,
                             DAT_EntityState.entityArray[local_58].field86_0xc8 + iVar31,
                             DAT_EntityState.entityArray[local_58].field87_0xca + iVar18,iVar17);
                  Text::TextManager::renderNumberToScreen2
                            (&DAT_TextManagerObject,
                             DAT_EntityState.entityArray[local_58].displayValue,
                             DAT_EntityState.entityArray[local_58].field88_0xcc + iVar31,
                             DAT_EntityState.entityArray[local_58].field89_0xce + iVar18,TTA_LEFT,
                             local_c,0x12,FALSE,iVar17);
                  DAT_TextManagerObject.textSurfaceTarget = RT_SCREEN_MENU;
                  DAT_TextManagerObject.field8_0x20 = 0;
                }
                goto LAB_004eb7db;
              }
              uVar36 = (uint)DAT_EntityState.entityArray[local_58].nextEntityOnThisTileByID;
            }
            local_58 = uVar36;
            if (uVar36 == 0) break;
          }
        }
        if ((iVar19 != 0) && (iVar19 < 2000)) {
          DAT_CurrentlyRenderedSpriteID =
               (GmIDInt)DAT_LandscapeState.trees[iVar19].treeTypeBasedValue1;
          iVar17 = DAT_LandscapeState.trees[iVar19].animationFrameUnk;
          iVar18 = GMTotalPicturesProcessed[DAT_CurrentlyRenderedSpriteID];
          iVar26 = iVar18 + -1 + iVar17;
          if ((0 < (int)DAT_CurrentlyRenderedSpriteID) && ((iVar26 != 0 && (iVar17 != 0)))) {
            DAT_RenderedUnitOwner = DAT_LandscapeState.trees[iVar19].appleTreeColorVariation;
            DAT_TextureRenderCoreObject.mbr_0x10 = 1;
                    /* renders trees */
            UI::Rendering::TextureRenderCore::renderUnitAnimationUnk
                      (&DAT_TextureRenderCoreObject,
                       (DAT_RenderMap_DrawSomeX - DAT_LandscapeState.trees[iVar19].gmOriginX) + 0xe,
                       ((DAT_RenderMap_DrawSomeY - DAT_LandscapeState.trees[iVar19].gmOriginY) -
                       DAT_RenderMap_YOffset) + 6,
                       (int)DAT_GMImageHeaders.imh[iVar17 + iVar18 + -1].width,
                       (int)DAT_GMImageHeaders.imh[iVar17 + iVar18 + -1].height,
                       (byte *)(DAT_GMImageOffsets[iVar26] +
                               (int)DAT_TextureRenderCoreObject.gmProcessedImageData));
            DAT_TextureRenderCoreObject.mbr_0x10 = 0;
            if ((DAT_GameCore.gameMode_2 == GM_EDITOR) &&
               (DAT_LandscapeState.trees[iVar19].unknownDistanceRelatedToCrow != 0)) {
              UI::Rendering::TextureRenderCore::renderGM
                        (&DAT_TextureRenderCoreObject,GM_BODY_CROW,
                         DAT_ViewportRenderState.unknownCounterUntil_0x24 % 0xc + 0x49,
                         DAT_RenderMap_DrawSomeX + -0x1e,
                         (DAT_RenderMap_DrawSomeY - DAT_RenderMap_YOffset) + -0xdc);
            }
          }
          Audio::SFX::SFXState::notifyAmbientSoundEvent(&DAT_SFXState,4);
          Audio::SFX::SFXState::notifyAmbientSoundEvent(&DAT_SFXState,8);
        }
        if (((DAT_00ed3170 != 0) && ((int)DAT_00ed3170 < 0xff)) && (bVar12)) {
          uVar36 = (uint)(short)DAT_TileMapState.MiscDisplayLayer[iVar30];
          DAT_00ed317c = uVar36 & 3;
          if ((DAT_00ed3148 & 0x100) == 0) {
            DAT_GmImageAddressToBeRendered = (uint)DAT_TileMapState.PillarGFXLayer[iVar30];
            if ((DAT_00ed3148 & 0x100000) == 0) {
              DAT_00ed316c = DAT_GmImageAddressToBeRendered;
              if ((uVar36 & 0x800) == 0) {
                BlitMapImageWithVerticalClip();
              }
              else {
                BlitMapImageWithVerticalClipAndYOffset();
              }
              if (bVar14) {
                UI::Rendering::TextureRenderCore::renderGMWithBlending
                          (&DAT_TextureRenderCoreObject,GID_FLOATS,DAT_RenderMap_ImageID + 8,
                           DAT_RenderMap_DrawSomeX,
                           (DAT_00ed3154 - DAT_RenderMap_YOffset) + 9 + DAT_RenderMap_DrawSomeY,0x18
                          );
              }
            }
            else {
              if (DAT_GmImageAddressToBeRendered == 0x20) {
                DAT_GmImageAddressToBeRendered = GMTotalPicturesProcessed[9] + 0x1f;
              }
              else {
                iVar30 = DAT_GmImageAddressToBeRendered +
                         DAT_ViewportRenderState.unknownCounterUntil_0x10;
                if (0x32 < iVar30) {
                  iVar30 = iVar30 + -0x10;
                }
                DAT_GmImageAddressToBeRendered = iVar30 + -1 + GMTotalPicturesProcessed[9];
                if ((0x20 < (int)DAT_00ed3170) &&
                   ((int)(DAT_RenderMap_DrawSomeY - DAT_00ed3170) < local_5c + -0xa0)) {
                  Audio::SFX::SFXState::notifyAmbientSoundEvent(&DAT_SFXState,6);
                }
              }
              DAT_00ed316c = DAT_GmImageAddressToBeRendered;
              if ((uVar36 & 0x800) == 0) goto LAB_004eb9a4;
              BlitMapImageWithVerticalClipAndYOffset();
            }
          }
          else {
            DAT_GmImageAddressToBeRendered = (uint)DAT_TileMapState.WallGFXLayer[iVar30];
            DAT_00ed316c = DAT_GmImageAddressToBeRendered;
            if (local_54 != 0) {
              DAT_00ed316c = (uint)DAT_TileMapState.PillarGFXLayer[iVar30];
            }
LAB_004eb9a4:
            BlitMapImageWithVerticalClip();
          }
        }
      }
      else {
        DAT_GmImageAddressToBeRendered = GMTotalPicturesProcessed[0x26] + 0x140;
        DAT_RenderMap_YOffset = 0;
        UI::Rendering::RenderTerrainTilesCenterPiece();
      }
      DAT_RenderMap_DrawSomeX = DAT_RenderMap_DrawSomeX + 0x20;
    }
    iVar23 = _zoomOffset;
    if (iVar35 == iVar27) {
      DAT_RenderMap_DrawSomeX = DAT_ViewportRenderState.viewportState.unknownScreenXRelated + 0x10;
      iVar35 = iVar27;
    }
    else {
      iVar35 = iVar27 + 1;
      DAT_RenderMap_DrawSomeX = DAT_ViewportRenderState.viewportState.unknownScreenXRelated;
    }
    for (; iVar23 < iVar35; iVar23 = iVar23 + 1) {
      iVar30 = DAT_ViewportRenderState.screenPointToTileNumber[iVar23 + iVar22 + -8];
      DAT_00ed3148 = DAT_TileMapState.LogicLayer[iVar30];
      if ((DAT_00ed3148 & 0x30) == 0) {
        if ((iVar23 < 2) || (bVar12 = true, iVar35 + -2 <= iVar23)) {
          bVar12 = false;
        }
        uVar36 = (uint)DAT_TileMapState.FloatingLayer[iVar30];
        DAT_RenderMap_ImageID = (uint)DAT_TileMapState.ConstructionGFXLayer[iVar30];
        DAT_GmImageAddressToBeRendered = (uint)DAT_TileMapState.GfxLayer[iVar30];
        if (DAT_RenderMap_ImageID != 0) {
          DAT_GmImageAddressToBeRendered = DAT_RenderMap_ImageID;
        }
        DAT_RenderMap_YOffset =
             DAT_TileMapState.heightBasedScreenYOffset[DAT_TileMapState.HeightLayer[iVar30]];
        puVar1 = DAT_TileMapState.MiscDisplayLayer + iVar30;
        uVar33 = (uint)(short)DAT_TileMapState.BuildingLayer[iVar30];
        DAT_00ed3154 = -(uint)((*puVar1 & 0x20) != 0) & 0x5a;
        if (bVar13) {
          if (uVar33 == 0) {
            if ((DAT_00ed3148 & 0x100) == 0) {
              if ((((char)DAT_00ed3148 < '\0') &&
                  (1999 < (short)DAT_TileMapState.OrganismLayer[iVar30])) &&
                 (iVar26 = (short)DAT_TileMapState.OrganismLayer[iVar30] * 0x20,
                 1 < *(short *)((int)&DAT_LandscapeState.trees[0x636].appleTreeColorVariation +
                               iVar26 + 2))) {
                iVar19 = Map::LandscapeState::getRandomRockImageOffset
                                   (&DAT_LandscapeState,
                                    ((byte)DAT_TileMapState.RandomLayer[iVar30] & 3) + 1);
                DAT_GmImageAddressToBeRendered =
                     iVar19 + -1 +
                     GMTotalPicturesProcessed
                     [*(short *)((int)&DAT_LandscapeState.trees[0x636].animationFrameUnk +
                                iVar26 + 2)];
              }
            }
            else if ((DAT_00ed3148 & 0x800) == 0) {
              if ((DAT_00ed3148 & 0x200) != 0) {
                DAT_00ed3148 = DAT_00ed3148 & 1;
                DAT_GmImageAddressToBeRendered =
                     (DAT_00ed314c & 3) + 0x24 + GMTotalPicturesProcessed[0x9d];
              }
            }
            else {
              DAT_00ed3148 = DAT_00ed3148 & 1;
              if ((DAT_GmImageAddressToBeRendered == GMTotalPicturesProcessed[0xc] + 0x86U) ||
                 (DAT_GmImageAddressToBeRendered == GMTotalPicturesProcessed[0xc] + 0x88U)) {
                DAT_GmImageAddressToBeRendered = GMTotalPicturesProcessed[0x9d] + 0x2a;
              }
              else {
                DAT_GmImageAddressToBeRendered = GMTotalPicturesProcessed[0x9d] + 0x28;
              }
            }
          }
          else {
            BVar7 = DAT_BuildingsState.buildings[uVar33].buildingType;
            iVar26 = DAT_MapRenderDefinedData.DAT_BuildingRenderSomeTypeArray[(short)BVar7];
            if (iVar26 == 3) {
              uVar25 = (uint)((*puVar1 & 4) != 0);
              if (BVar7 == BT_WOODCUTTERSHUT) {
                DAT_GmImageAddressToBeRendered = uVar25 + 0x18 + GMTotalPicturesProcessed[0x9d];
              }
              else if (BVar7 == BT_HUNTERSHUT) {
                DAT_GmImageAddressToBeRendered = uVar25 + 0x1a + GMTotalPicturesProcessed[0x9d];
              }
              else if (BVar7 == BT_DAIRYFARM) {
                DAT_GmImageAddressToBeRendered = uVar25 + 0x1c + GMTotalPicturesProcessed[0x9d];
              }
              else {
                DAT_GmImageAddressToBeRendered = uVar25 + 0x1e + GMTotalPicturesProcessed[0x9d];
              }
            }
            else if (-1 < iVar26) {
              DAT_GmImageAddressToBeRendered =
                   (DAT_00ed314c & 3) + GMTotalPicturesProcessed[0x9d] +
                   ((uVar33 & 1) + iVar26 * 2) * 4;
            }
          }
          DAT_RenderMap_YOffset = 8;
        }
        if (uVar33 != 0) {
          if (((local_1c < iVar37) && (bVar12)) && (4 < iVar23)) {
            psVar16 = &DAT_BuildingsState.buildings[uVar33].surfaceAreaUnk;
            *psVar16 = *psVar16 + 1;
          }
          uVar8 = *DAT_ViewportRenderState.viewportState.ptrColor;
          *DAT_ViewportRenderState.viewportState.ptrColor = COL_MAGENTA.shortValue;
          if ((DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].direction != 0) && (bVar12)) {
            iVar26 = (int)DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].tileOffset;
                    /* renders building sprite ontop of tilemap */
            UI::Rendering::TextureRenderCore::renderFunctionResponsibleForManyGameObjects
                      (&DAT_TextureRenderCoreObject,
                       (char)DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].
                             horizontalOffsetImage + DAT_RenderMap_DrawSomeX,
                       ((DAT_00ed3154 - DAT_RenderMap_YOffset) - iVar26) + DAT_RenderMap_DrawSomeY,
                       (int)(char)DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].
                                  buildingWidth,iVar26 + 7,
                       (ushort *)
                       (DAT_GMImageOffsets[DAT_GmImageAddressToBeRendered] + 0x200 +
                       (int)DAT_TextureRenderCoreObject.gmProcessedImageData));
          }
          if ((!bVar13) ||
             (DAT_MapRenderDefinedData.DAT_BuildingRenderSomeTypeArray
              [(short)DAT_BuildingsState.buildings[uVar33].buildingType] < 0)) {
            if ((DAT_BuildingsState.buildings[uVar33].buildingType == BT_DRAWBRIDGE) &&
               ((DAT_TileMapState.refreshRelatedOne != 0 &&
                (iVar30 == DAT_ViewportRenderState.translationMatrix
                           [(short)DAT_BuildingsState.buildings[uVar33].y + 2].addXgetTile + 2 +
                           (int)(short)DAT_BuildingsState.buildings[uVar33].x)))) {
              renderBuildingAnimation
                        (&DAT_ViewportRenderState,uVar33,DAT_RenderMap_DrawSomeX + 0x10,
                         DAT_00ed3154 + 0x18 + DAT_RenderMap_DrawSomeY,iVar30,1);
            }
            uVar9 = *puVar1;
            if ((uVar9 & 0xc) != 0) {
              if (DAT_BuildingsState.buildings[uVar33].buildingType == BT_DRAWBRIDGE) {
                if (DAT_TileMapState.refreshRelatedOne != 0) {
                  if ((uVar9 & 0xc) == 0xc) {
                    renderBuildingAnimation
                              (&DAT_ViewportRenderState,uVar33,DAT_RenderMap_DrawSomeX + 0x10,
                               DAT_00ed3154 + 0x28 + DAT_RenderMap_DrawSomeY,iVar30,0);
                  }
                  else if ((uVar9 & 8) != 0) {
                    renderGmOverlayBuilding
                              (&DAT_ViewportRenderState,uVar33,DAT_RenderMap_DrawSomeX,
                               (DAT_00ed3154 - DAT_RenderMap_YOffset) + DAT_RenderMap_DrawSomeY,
                               iVar30);
                  }
                }
              }
              else {
                iVar26 = (DAT_00ed3154 - DAT_RenderMap_YOffset) + DAT_RenderMap_DrawSomeY;
                if ((uVar9 & 8) == 0) {
                  renderGmOverlayBuilding2
                            (&DAT_ViewportRenderState,uVar33,DAT_RenderMap_DrawSomeX,iVar26);
                }
                else {
                  renderGmOverlayBuilding
                            (&DAT_ViewportRenderState,uVar33,DAT_RenderMap_DrawSomeX,iVar26,iVar30);
                }
              }
            }
          }
          if (*DAT_ViewportRenderState.viewportState.ptrColor == COL_MAGENTA.shortValue) {
            *DAT_ViewportRenderState.viewportState.ptrColor = uVar8;
          }
          else {
            DAT_ViewportRenderState.viewportState.mouseRayUnitID = 0;
            DAT_ViewportRenderState.viewportState.mouseRayBuildingID = uVar33;
          }
        }
        if (((DAT_00ed3148 & 8) != 0) && ((*puVar1 & 0x4000) != 0)) {
          UI::Rendering::TextureRenderCore::renderGMWithAlphaMask
                    (&DAT_TextureRenderCoreObject,GID_FLOATS_NEW,DAT_TileMapState.field161_0x5549c0,
                     DAT_RenderMap_DrawSomeX + -0x23,
                     (DAT_00ed3154 - DAT_RenderMap_YOffset) + -0x4a + DAT_RenderMap_DrawSomeY,
                     GID_FLOATS_NEW,DAT_TileMapState.field161_0x5549c0 + 0x10,0);
          *puVar1 = *puVar1 & 0xbfff;
        }
        iVar26 = DAT_RenderMap_YOffset;
        if (uVar36 != 0) {
          if ((DAT_TileMapState.refreshRelatedOne != 0) && (!bVar13)) {
            if ((DAT_TileMapState.LogicLayer[iVar30] & 0x10000000U) == 0) {
              if ((DAT_TileMapState.LogicLayer[iVar30] & 0x100U) != 0) {
                if ((short)DAT_TileMapState.BuildingLayer[iVar30] == 0) {
                  iVar26 = DAT_RenderMap_YOffset + 4;
                }
                else if (DAT_BuildingsState.buildings[(short)DAT_TileMapState.BuildingLayer[iVar30]]
                         .buildingType == BT_WOODGATE1) {
                  iVar26 = DAT_RenderMap_YOffset + 6;
                }
                else {
                  iVar26 = DAT_RenderMap_YOffset + 0x14;
                }
              }
            }
            else {
              iVar19 = Map::Buildings::BuildingsState::getBuildingHeightForBuildingID
                                 ((int)(short)DAT_TileMapState.BuildingLayer[iVar30]);
              iVar26 = iVar26 + iVar19;
            }
          }
          do {
            uVar33 = DAT_ViewportRenderState.floatersArray[uVar36].variation;
            if ((uVar33 & 1) != 0) {
              iVar19 = iVar26;
              if (((((uVar33 & 8) != 0) && (DAT_TileMapState.refreshRelatedOne != 0)) && (!bVar13))
                 && (iVar19 = Map::TileMapState::getTotalHeightAt(&DAT_TileMapState,iVar30,0),
                    iVar19 < 0)) {
                iVar19 = -1 - iVar19;
              }
              if ((*puVar1 & 0x10) == 0) {
                uVar33 = DAT_ViewportRenderState.floatersArray[uVar36].variation;
                if ((uVar33 & 4) != 0) {
                  DAT_RenderedUnitOwner =
                       ~-(uint)((uVar33 & 0x10) != 0) & DAT_GameSynchronyState.currentPlayerSlotID;
                  DAT_CurrentlyRenderedSpriteID = DAT_ViewportRenderState.floatersArray[uVar36].gmID
                  ;
                  uVar33 = DAT_ViewportRenderState.floatersArray[uVar36].variation;
                }
                if ((uVar33 & 0x20) == 0) {
                  if ((uVar33 & 0xffff0000) == 0) {
                    UI::Rendering::TextureRenderCore::renderGM
                              (&DAT_TextureRenderCoreObject,
                               DAT_ViewportRenderState.floatersArray[uVar36].gmID,
                               DAT_ViewportRenderState.floatersArray[uVar36].imageID,
                               DAT_ViewportRenderState.floatersArray[uVar36].originX +
                               DAT_RenderMap_DrawSomeX,
                               (DAT_ViewportRenderState.floatersArray[uVar36].originY - iVar19) +
                               DAT_RenderMap_DrawSomeY);
                  }
                  else {
                    UI::Rendering::TextureRenderCore::renderGMWithBlending
                              (&DAT_TextureRenderCoreObject,
                               DAT_ViewportRenderState.floatersArray[uVar36].gmID,
                               DAT_ViewportRenderState.floatersArray[uVar36].imageID,
                               DAT_ViewportRenderState.floatersArray[uVar36].originX +
                               DAT_RenderMap_DrawSomeX,
                               (DAT_ViewportRenderState.floatersArray[uVar36].originY - iVar19) +
                               DAT_RenderMap_DrawSomeY,(int)uVar33 >> 0x10);
                  }
                }
                else {
                  iVar17 = DAT_ViewportRenderState.floatersArray[uVar36].imageID;
                  GVar10 = DAT_ViewportRenderState.floatersArray[uVar36].gmID;
                  UI::Rendering::TextureRenderCore::renderGMWithAlphaMask
                            (&DAT_TextureRenderCoreObject,GVar10,iVar17,
                             DAT_ViewportRenderState.floatersArray[uVar36].originX +
                             DAT_RenderMap_DrawSomeX,
                             (DAT_ViewportRenderState.floatersArray[uVar36].originY - iVar19) +
                             DAT_RenderMap_DrawSomeY,GVar10,((int)uVar33 >> 0x10) + iVar17,0);
                }
              }
              else {
                scheduleUnitForBatchedRendering
                          (&DAT_ViewportRenderState,0,
                           DAT_ViewportRenderState.floatersArray[uVar36].originX +
                           DAT_RenderMap_DrawSomeX,
                           (DAT_ViewportRenderState.floatersArray[uVar36].originY - iVar19) +
                           DAT_RenderMap_DrawSomeY,
                           DAT_ViewportRenderState.floatersArray[uVar36].imageID,
                           DAT_ViewportRenderState.floatersArray[uVar36].variation,
                           DAT_ViewportRenderState.floatersArray[uVar36].gmID,0);
              }
            }
            uVar36 = DAT_ViewportRenderState.floatersArray[uVar36].id;
          } while (uVar36 != 0);
        }
        DAT_TileMapState.ConstructionGFXLayer[iVar30] = 0;
        *puVar1 = *puVar1 & 0x7fff;
      }
      DAT_RenderMap_DrawSomeX = DAT_RenderMap_DrawSomeX + 0x20;
    }
    if (iVar35 == iVar27) {
      _vpWidthPlus1_1 = iVar27;
      local_c = 200;
      DAT_RenderMap_DrawSomeX = DAT_ViewportRenderState.viewportState.unknownScreenXRelated + 0x10;
    }
    else {
      _vpWidthPlus1_1 = iVar27 + 1;
      local_c = 0xc9;
      DAT_RenderMap_DrawSomeX = DAT_ViewportRenderState.viewportState.unknownScreenXRelated;
    }
    if ((!bVar13) && (local_48 = _zoomOffset, _zoomOffset < _vpWidthPlus1_1)) {
      local_20 = DAT_ViewportRenderState.screenPointToTileNumber + _zoomOffset + iVar22 + -8;
      do {
        iVar35 = *local_20;
        DAT_GmImageAddressToBeRendered = (uint)DAT_TileMapState.AlphaGFXLayer[iVar35];
        if ((DAT_GmImageAddressToBeRendered != 0) &&
           ((DAT_TileMapState.MiscDisplayLayer[iVar35] & 0x3c0) == 0)) {
          if ((local_48 < 2) || (_vpWidthPlus1_1 + -2 <= local_48)) {
            bVar12 = false;
          }
          else {
            bVar12 = true;
          }
          DAT_00ed3148 = DAT_TileMapState.LogicLayer[iVar35];
          if ((DAT_00ed3148 & 0x400) != 0) {
            psVar16 = &DAT_BuildingsState.buildings[(short)DAT_TileMapState.BuildingLayer[iVar35]].
                       tickRelatedVisuallyActiveIndicator;
            sVar34 = *psVar16;
            if (((0 < sVar34) && (sVar34 < 5)) && (bVar12)) {
              DAT_00ed3170 = (uint)DAT_TileMapState.ShowHiLayer[iVar35];
              DAT_RenderMap_YOffset =
                   DAT_TileMapState.heightBasedScreenYOffset[DAT_TileMapState.HeightLayer[iVar35]];
              ApplyBlending(((int)sVar34 << 5) / 5);
              if (DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].direction != 0) {
                iVar35 = (int)DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].tileOffset;
                UI::Rendering::TextureRenderCore::renderInterfaceOrBuildingOccupationArea
                          (&DAT_TextureRenderCoreObject,
                           (char)DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].
                                 horizontalOffsetImage + DAT_RenderMap_DrawSomeX,
                           (DAT_RenderMap_DrawSomeY - DAT_RenderMap_YOffset) - iVar35,
                           (int)(char)DAT_GMImageHeaders.imh[DAT_GmImageAddressToBeRendered].
                                      buildingWidth,iVar35 + 7,
                           (ushort *)
                           (DAT_GMImageOffsets[DAT_GmImageAddressToBeRendered] + 0x200 +
                           (int)DAT_TextureRenderCoreObject.gmProcessedImageData),
                           ((int)*psVar16 << 5) / 5);
              }
            }
          }
        }
        local_20 = local_20 + 1;
        DAT_RenderMap_DrawSomeX = DAT_RenderMap_DrawSomeX + 0x20;
        local_48 = local_48 + 1;
      } while (local_48 < _vpWidthPlus1_1);
    }
    iVar22 = iVar22 + local_c;
    DAT_RenderMap_DrawSomeY = DAT_RenderMap_DrawSomeY + 8;
    local_1c = local_1c + 1;
  }
  renderUnits(&DAT_ViewportRenderState);
  renderUnits(&DAT_ViewportRenderState);
  renderUnits(&DAT_ViewportRenderState);
  renderUnits(&DAT_ViewportRenderState);
  renderUnits(&DAT_ViewportRenderState);
  if ((DAT_TileMapState.mapSize == 0xa0) &&
     (DAT_WindowAndDirectDraw.currentGameResolution == SRE_1024x768)) {
    if (DAT_ViewportRenderState.viewportState.isZoomedOutUnk != 0) {
      if ((DAT_GameCore.activeMenuTab.tabType == BASMTT_SIEGETENT_SIEGETOWER) ||
         (DAT_GameCore.activeMenuTab.tabType == BASMTT_SIEGETENT_SHIELD)) {
        DAT_PencilRenderCore.surfaceTarget = RT_MAP_GAME;
        UI::Rendering::PencilRenderCore::drawBlendedBlackBox
                  (&DAT_PencilRenderCore,0,0x2cc,0xfd8,0x2cc,0x1a);
        UI::Rendering::PencilRenderCore::drawBlendedBlackBox
                  (&DAT_PencilRenderCore,0,0x2cd,0xfd8,0x2cd,0x14);
        UI::Rendering::PencilRenderCore::drawBlendedBlackBox
                  (&DAT_PencilRenderCore,0,0x2ce,0xfd8,0x2ce,0xe);
        UI::Rendering::PencilRenderCore::drawBlendedBlackBox
                  (&DAT_PencilRenderCore,0,0x2cf,0xfd8,0x2cf,8);
        UI::Rendering::PencilRenderCore::drawColorBox
                  (&DAT_PencilRenderCore,0,0x2d0,0xfd8,0x7f1,COL_BLACK.shortValue);
        DAT_PencilRenderCore.surfaceTarget = RT_SCREEN_MENU;
      }
      goto LAB_004ec57a;
    }
LAB_004ec582:
    iVar35 = DAT_ViewportRenderState.viewportState.currentCameraOffsetX +
             DAT_MouseState.screenSpaceX;
    iVar32 = DAT_ViewportRenderState.viewportState.currentCameraOffsetY +
             DAT_MouseState.screenSpaceY;
    iVar27 = iVar32;
    iVar37 = iVar35;
  }
  else {
LAB_004ec57a:
    if (DAT_ViewportRenderState.viewportState.isZoomedOutUnk == 0) goto LAB_004ec582;
    iVar32 = DAT_ViewportRenderState.viewportState.currentCameraOffsetY +
             DAT_MouseState.screenSpaceY;
    iVar35 = DAT_ViewportRenderState.viewportState.currentCameraOffsetX +
             DAT_MouseState.screenSpaceX;
    iVar27 = DAT_ViewportRenderState.viewportState.currentCameraOffsetY +
             DAT_MouseState.screenSpaceY * 2;
    iVar37 = DAT_ViewportRenderState.viewportState.currentCameraOffsetX + 0xa0 +
             DAT_MouseState.screenSpaceX * 2;
  }
  if (DAT_ViewportRenderState.viewportState.field0_0x0 != 0) {
    if (DAT_MouseState.field68_0x1dc < 0x3e9) {
      if (DAT_MouseState.field68_0x1dc != 1000) {
        switch(DAT_MouseState.field68_0x1dc) {
        case 1:
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,GM_CURSORS,0x51,
                     iVar37 - DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray[0x6b].
                              originX,
                     (iVar27 - DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray[0x6b].
                               originY) + 0x2d);
          break;
        case 3:
          UI::Rendering::TextureRenderCore::renderGMWithBlending
                    (&DAT_TextureRenderCoreObject,DAT_TileMapState.field163_0x5549c8,
                     DAT_TileMapState.field162_0x5549c4 + 0x10 + DAT_TileMapState.field161_0x5549c0,
                     iVar37 - DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray
                              [DAT_TileMapState.field163_0x5549c8].originX,
                     iVar27 - DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray
                              [DAT_TileMapState.field163_0x5549c8].originY,0x15);
        case 2:
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,DAT_TileMapState.field163_0x5549c8,
                     DAT_TileMapState.field162_0x5549c4 + DAT_TileMapState.field161_0x5549c0,
                     iVar37 - DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray
                              [DAT_TileMapState.field163_0x5549c8].originX,
                     iVar27 - DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray
                              [DAT_TileMapState.field163_0x5549c8].originY);
          break;
        case 4:
          UI::Rendering::TextureRenderCore::renderGM
                    (&DAT_TextureRenderCoreObject,DAT_TileMapState.field163_0x5549c8,
                     DAT_TileMapState.field162_0x5549c4,iVar37 + -8,iVar27 + -8);
          break;
        case 5:
          iVar32 = DAT_TileMapState.field165_0x5549d0 % DAT_TileMapState.field164_0x5549cc +
                   DAT_TileMapState.field162_0x5549c4;
          UI::Rendering::TextureRenderCore::renderGMWithAlphaMask
                    (&DAT_TextureRenderCoreObject,DAT_TileMapState.field163_0x5549c8,iVar32,
                     iVar37 - DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray
                              [DAT_TileMapState.field163_0x5549c8].originX,
                     iVar27 - DAT_TextureRenderCoreObject.gmFileHeaderColorpaletteArray
                              [DAT_TileMapState.field163_0x5549c8].originY,
                     DAT_TileMapState.field163_0x5549c8,DAT_TileMapState.field164_0x5549cc + iVar32,
                     0);
        }
        goto switchD_004ec5fa_default;
      }
      DAT_TextureRenderCoreObject.isZoom2 = 0;
      UI::Rendering::TextureRenderCore::renderGM
                (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x7b,iVar35 + 0x1c,iVar32 + 4);
      DAT_TextManagerObject.textSurfaceTarget = RT_MAP_GAME;
      Text::TextManager::renderInGameTextWithShadow
                (&DAT_TextManagerObject,"(",iVar35 + 0x3c,iVar32 + 7,TTA_LEFT,0xb8eefb,0,0x12,FALSE,
                 0);
      if (DAT_GameCore.gameMode_2 == GM_SIEGE_THAT) {
        iVar27 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                 startResources[4] - DAT_TileMapState.wallPlacementCost;
      }
      else {
        iVar27 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
                 currentResources[4] - DAT_TileMapState.wallPlacementCost;
      }
    }
    else {
      if (DAT_MouseState.field68_0x1dc != 0x3e9) goto switchD_004ec5fa_default;
      DAT_TextureRenderCoreObject.isZoom2 = 0;
      UI::Rendering::TextureRenderCore::renderGM
                (&DAT_TextureRenderCoreObject,GM_INTERFACE_ICONS2,0x7e,iVar35 + 0x1c,iVar32 + 4);
      DAT_TextManagerObject.textSurfaceTarget = RT_MAP_GAME;
      Text::TextManager::renderInGameTextWithShadow
                (&DAT_TextManagerObject,"(",iVar35 + 0x3c,iVar32 + 7,TTA_LEFT,0xb8eefb,0,0x12,FALSE,
                 0);
      iVar27 = DAT_GameState.playerDataArray[DAT_GameSynchronyState.currentPlayerSlotID].
               currentResources[2] - DAT_TileMapState.wallPlacementCost;
    }
    Text::TextManager::renderNumber2
              (&DAT_TextManagerObject,iVar27,iVar35 + 0x3c,iVar32 + 7,TTA_LEFT,0xb8eefb,0,0x12,TRUE,
               0);
    Text::TextManager::renderInGameTextWithShadow
              (&DAT_TextManagerObject,")",iVar35 + 0x3c,iVar32 + 7,TTA_LEFT,0xb8eefb,0,0x12,TRUE,0);
    DAT_TextManagerObject.textSurfaceTarget = RT_SCREEN_MENU;
  }
switchD_004ec5fa_default:
  DAT_MouseState.field68_0x1dc = -1;
  clearAllFloatingLayerElements(&DAT_ViewportRenderState);
  UI::Rendering::TextureRenderCore::setMapSurfaceHeightRangeUnk(&DAT_TextureRenderCoreObject);
  DAT_TextureRenderCoreObject.isZoom2 = 0;
  DAT_TileMapState.field159_0x5549b8 = 0;
  return;
switchD_004eb2c9_caseD_4d:
  scheduleUnitForBatchedRendering
            (&DAT_ViewportRenderState,0xffffffff,
             ((int)DAT_EntityState.entityArray[local_58].x1 -
             (int)DAT_EntityState.entityArray[local_58].originX) + DAT_RenderMap_DrawSomeX,
             (((int)DAT_EntityState.entityArray[local_58].y1 -
              (int)DAT_EntityState.entityArray[local_58].originY) - iVar17) +
             DAT_RenderMap_DrawSomeY,DAT_EntityState.entityArray[local_58].graphicType2,
             (int)DAT_EntityState.entityArray[local_58].unkMinusOne,
             (int)DAT_EntityState.entityArray[local_58].imageID,0);
  iVar26 = DAT_RenderMap_YOffset;
  goto LAB_004eb439;
}


// ================= _HoldStrong::Map::Units::UnitsState::setRandomNumberOnCows @ 00530880 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Units::UnitsState::setRandomNumberOnCows(UnitsState *this,int playerID)

{
  short *psVar1;
  int iVar2;
  
  iVar2 = 0;
  if (0 < (int)DAT_UnitsState.maxUnitCount) {
    psVar1 = &DAT_UnitsState.units[0].dying;
    do {
      if ((((psVar1[-0x10a] == ULS_NORMAL) && (*psVar1 == 0)) && (psVar1[-0x109] == UT_COW)) &&
         (psVar1[-0x105] == playerID)) {
        psVar1[0x8a] = SEC_RNG.currentNumber2 % 300;
        Random::RNG::nextRandomNumber2(&SEC_RNG);
      }
      iVar2 = iVar2 + 1;
      psVar1 = psVar1 + 0x248;
    } while (iVar2 < (int)DAT_UnitsState.maxUnitCount);
  }
  return;
}


// ================= _HoldStrong::Map::Units::UnitsState::spawnUnit @ 0053e440 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Map::Units::UnitsState::spawnUnit
          (UnitsState *this,int playerID,int displayColor,int microXPosition,int microYPosition,
          int terrainHeight,UnitType unitType)

{
  dword dVar1;
  short sVar2;
  UnitLogicStateShort *pUVar3;
  int iVar4;
  int iVar5;
  short sVar6;
  int unitID;
  
  unitID = 1;
                    /* Loop until we find free slot. */
  pUVar3 = &DAT_UnitsState.units[1].logicalState;
  do {
    if (*pUVar3 == ULS_INVISIBLE) break;
    if (0x9c2 < unitID) {
      return 0;
    }
    unitID = unitID + 1;
    pUVar3 = pUVar3 + 0x248;
  } while (unitID < 0x9c4);
  if ((int)DAT_UnitsState.maxUnitCount <= unitID) {
    DAT_UnitsState.maxUnitCount = unitID + 1;
  }
  DAT_UnitsState.units[unitID].uid = DAT_GameCore.uniqueGameObjectTracker;
  dVar1 = DAT_GameCore.mapTimeInTicks;
  DAT_GameCore.uniqueGameObjectTracker = DAT_GameCore.uniqueGameObjectTracker + 1;
  DAT_UnitsState.units[unitID].logicalState = 1;
  DAT_UnitsState.units[unitID].owner = (short)playerID;
  DAT_UnitsState.units[unitID].terrainOrClimbHeight = (short)terrainHeight;
  DAT_UnitsState.units[unitID].microXPosition = (short)microXPosition + 4;
  DAT_UnitsState.units[unitID].time = dVar1;
  DAT_UnitsState.units[unitID].calculatedOwnerPlayerIndex = (int)(short)displayColor;
  DAT_UnitsState.units[unitID].microYPosition = (short)microYPosition + 4;
  DAT_UnitsState.units[unitID].facingDirection = 0;
  DAT_UnitsState.units[unitID].displayColorPlayerID = (short)displayColor;
  setUnitValues(&DAT_UnitsState,unitID,unitType);
  if (unitType == UT_S_TOWER) {
    DAT_UnitsState.units[unitID].calculatedOwnerPlayerIndex = 0;
    DAT_UnitsState.units[unitID].displayColorPlayerID = 0;
  }
  else if (unitType == UT_CAGEDOG) {
    DAT_UnitsState.units[unitID].calculatedOwnerPlayerIndex = 0;
  }
  iVar4 = (int)DAT_UnitsState.units[unitID].microXPosition;
  iVar5 = (int)DAT_UnitsState.units[unitID].microYPosition;
  sVar2 = (short)((int)(iVar5 + (iVar5 >> 0x1f & 7U)) >> 3);
  DAT_UnitsState.units[unitID].mimicCurrentYPosition = sVar2;
  DAT_UnitsState.units[unitID].y = sVar2;
  DAT_UnitsState.units[unitID].destinationY_2Unk = sVar2;
  sVar6 = (short)((int)(iVar4 + (iVar4 >> 0x1f & 7U)) >> 3);
  DAT_UnitsState.units[unitID].mimicCurrentXPosition = sVar6;
  DAT_UnitsState.units[unitID].x = sVar6;
  DAT_UnitsState.units[unitID].destinationX_2Unk = sVar6;
  DAT_UnitsState.units[unitID].movementRelated = 8;
  DAT_UnitsState.units[unitID].field108_0xe8 = 0;
  iVar4 = DAT_ViewportRenderState.translationMatrix[sVar2].addXgetTile;
  DAT_UnitsState.units[unitID].targetingType = 0;
  DAT_UnitsState.units[unitID].tile = sVar6 + iVar4;
  DAT_UnitsState.units[unitID].fixedRng = (int)SEC_RNG.currentNumber2;
  Random::RNG::nextRandomNumber2(&SEC_RNG);
  if (unitType == UT_S_CATAPULT) {
    if (DAT_GameSynchronyState.currentPlayerFullIDArray[playerID] == -1) {
      DAT_UnitsState.units[unitID].stoneAmmunition =
           (-(ushort)(DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) & 0xffec) + 0x28;
      goto LAB_0053e69d;
    }
  }
  else {
    if (unitType != UT_S_TREBUCHET) {
      if (unitType == UT_S_MANGONEL) {
        if ((short)DAT_TileMapState.BuildingLayer[DAT_UnitsState.units[unitID].tile] != 0) {
          DAT_BuildingsState.buildings
          [(short)DAT_TileMapState.BuildingLayer[DAT_UnitsState.units[unitID].tile]].
          containsSiegeMangonel1OrBallista2 = 1;
        }
      }
      else if (unitType == UT_S_BALLISTA) {
        if ((short)DAT_TileMapState.BuildingLayer[DAT_UnitsState.units[unitID].tile] != 0) {
          DAT_BuildingsState.buildings
          [(short)DAT_TileMapState.BuildingLayer[DAT_UnitsState.units[unitID].tile]].
          containsSiegeMangonel1OrBallista2 = 2;
        }
      }
      else if (unitType == UT_CHILD) {
        if ((DAT_UnitsState.units[unitID].fixedRng & 0x80) != 0) {
          DAT_UnitsState.units[unitID].spriteID = 0x81;
        }
        assignNameToUnit(&DAT_UnitsState,unitID);
      }
      goto LAB_0053e69d;
    }
    if (DAT_GameSynchronyState.currentPlayerFullIDArray[playerID] == -1) {
      DAT_UnitsState.units[unitID].stoneAmmunition =
           (-(ushort)(DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) & 0xffec) + 0x28;
      goto LAB_0053e69d;
    }
  }
  DAT_UnitsState.units[unitID].stoneAmmunition = 0x14;
LAB_0053e69d:
  commitPendingUnitPosition(&DAT_UnitsState,unitID);
  updateMicroPosition(&DAT_UnitsState,unitID);
  return unitID;
}


// ================= _HoldStrong::Map::Units::UnitsState::changeUnitType @ 0053e6c0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall _HoldStrong::Map::Units::UnitsState::changeUnitType(UnitsState *this,int unitID)

{
  UnitTypeShort UVar1;
  short sVar2;
  
  DAT_UnitsState.units[unitID].state = (UnitStateUnion)DAT_UnitsState.units[unitID].state_2;
  UVar1 = DAT_UnitsState.units[unitID].unitType;
  DAT_UnitsState.units[unitID].logicalState = ULS_NORMAL;
  DAT_UnitsState.units[unitID].goToRallyPoint = 1;
  DAT_UnitsState.units[unitID].unitType_3 = UVar1;
  DAT_UnitsState.units[unitID].substate = -1;
  if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
    UVar1 = DAT_UnitsState.units[unitID].unitTypeToChangeInto;
                    /* < E_ARCHER (basic worker?) */
    if ((short)UVar1 < 0x16) {
      DAT_UnitsState.units[unitID].calculatedOwnerPlayerIndex = 0;
    }
    else {
                    /* is army member */
      if (((short)UVar1 < 0x1f) || (0x45 < (short)UVar1)) {
        DAT_UnitsState.units[unitID].calculatedOwnerPlayerIndex =
             (int)DAT_UnitsState.units[unitID].owner;
      }
      else {
        DAT_UnitsState.units[unitID].calculatedOwnerPlayerIndex = 0;
      }
    }
    if ((DAT_UnitsState.units[unitID].calculatedOwnerPlayerIndex != 0) ||
       (sVar2 = DAT_UnitsState.units[unitID].owner, sVar2 < 2)) goto LAB_0053e776;
  }
  else {
    sVar2 = DAT_UnitsState.units[unitID].owner;
  }
  DAT_UnitsState.units[unitID].calculatedOwnerPlayerIndex = (int)sVar2;
LAB_0053e776:
  setUnitValues(&DAT_UnitsState,unitID,(int)(short)DAT_UnitsState.units[unitID].unitTypeToChangeInto
               );
  return unitID;
}

