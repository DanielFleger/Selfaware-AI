
// ================= _HoldStrong::Global::UpdatePitchRig @ 00410ee0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdatePitchRig(void)

{
  int *piVar1;
  short *psVar2;
  byte bVar3;
  short sVar4;
  int iVar5;
  int iVar6;
  bool bVar7;
  
  iVar6 = DAT_CurrentBuildingID;
  piVar1 = &DAT_GameState.playerDataArray[DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner]
            .countPitchRigs;
  *piVar1 = *piVar1 + 1;
  bVar7 = false;
  DAT_BuildingsState.buildings[iVar6].renderAnimation =
       (ushort)(DAT_BuildingsState.buildings[iVar6].workers[0] != 0);
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar6);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar6 = DAT_CurrentBuildingID * 0x32c;
  sVar4 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].state;
  if (sVar4 == 0) {
    if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationActive != 0) {
      if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex == 3) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x,
                   (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,FX_PITCH_SCOOP)
        ;
      }
      if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex == 0x14) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x,
                   (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,FX_PITCH_POUR);
      }
      if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex == 1) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x,
                   (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,
                   FX_PITCH_WATERLAP);
      }
      sVar4 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex;
      if ((sVar4 == 10) || (sVar4 == 0x19)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x,
                   (int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,FX_MUDBUB);
      }
    }
    iVar5 = DAT_CurrentBuildingID;
    iVar6 = DAT_CurrentBuildingID * 0x32c;
    bVar3 = DAT_BuildingDefinedData.field132_0x697c
            [DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex];
    if ('\0' < (char)bVar3) {
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationFrame = (int)(char)bVar3;
    }
    bVar7 = (char)bVar3 < '\x01';
    sVar4 = DAT_BuildingsState.buildings[iVar5].animationIndex;
    if (sVar4 == 0) {
      DAT_BuildingsState.buildings[iVar5].animationFrame = 0;
      DAT_BuildingsState.buildings[iVar5].field66_0xbe = 0x1f;
    }
    else {
      if (0x1d < sVar4) goto LAB_004112c0;
      psVar2 = &DAT_BuildingsState.buildings[iVar5].field66_0xbe;
      *psVar2 = *psVar2 + -1;
    }
LAB_004112c7:
    if (bVar7) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].animationIndex + iVar6) = 0;
      sVar4 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                        iVar6 + -8);
      if (sVar4 == 0) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar6 + -8) = 1;
      }
      else if (sVar4 == 1) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar6 + -8) = 2;
      }
      else if (sVar4 == 2) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar6 + -8) = 3;
      }
      else if (sVar4 == 3) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar6 + -8) = 4;
      }
      else if (sVar4 == 4) {
        piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].field13_0x28 + iVar6);
        *piVar1 = *piVar1 + 1;
        *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].field14_0x2c + iVar6) = 1;
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar6 + -8) = 0;
      }
    }
  }
  else {
    if (((sVar4 == 1) || (sVar4 == 2)) || (sVar4 == 3)) {
      if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationActive != 0) {
        if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex == 3) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x
                     ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,
                     FX_PITCH_SCOOP);
        }
        if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex == 0x14) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x
                     ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,
                     FX_PITCH_POUR);
        }
        if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex == 1) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x
                     ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,
                     FX_PITCH_WATERLAP);
        }
        sVar4 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex;
        if ((sVar4 == 10) || (sVar4 == 0x19)) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x
                     ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,FX_MUDBUB);
        }
      }
      iVar6 = DAT_CurrentBuildingID * 0x32c;
      if ((char)DAT_BuildingDefinedData.field131_0x6948
                [DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex] < '\x01') {
        bVar7 = true;
      }
      else {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationFrame =
             (int)(char)DAT_BuildingDefinedData.field131_0x6948
                        [DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex];
      }
LAB_004112c0:
      *(undefined2 *)
       ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar6 + -0x62) = 0;
      goto LAB_004112c7;
    }
    if (sVar4 == 4) {
      if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationActive != 0) {
        if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex == 3) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x
                     ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,
                     FX_PITCH_SCOOP);
        }
        if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex == 0x14) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x
                     ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,
                     FX_PITCH_POUR);
        }
        if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex == 1) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x
                     ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,
                     FX_PITCH_WATERLAP);
        }
        sVar4 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex;
        if ((sVar4 == 10) || (sVar4 == 0x19)) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].x
                     ,(int)(short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].y,FX_MUDBUB);
        }
      }
      iVar5 = DAT_CurrentBuildingID;
      iVar6 = DAT_CurrentBuildingID * 0x32c;
      bVar3 = DAT_BuildingDefinedData.field133_0x69b4
              [DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex];
      if ('\0' < (char)bVar3) {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationFrame = (int)(char)bVar3;
      }
      bVar7 = (char)bVar3 < '\x01';
      sVar4 = DAT_BuildingsState.buildings[iVar5].animationIndex;
      if (0x27 < sVar4) {
        DAT_BuildingsState.buildings[iVar5].field66_0xbe = sVar4 + -0x28;
      }
      goto LAB_004112c7;
    }
  }
  if (*(short *)((int)&DAT_BuildingsState.buildings[0].animationIncrement + iVar6) != 0) {
    sVar4 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                      iVar6 + -0x62);
    if (0x1f < sVar4) {
      *(undefined2 *)
       ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar6 + -0x62) = 0x1f
      ;
      goto LAB_00411360;
    }
    if (-1 < sVar4) goto LAB_00411360;
  }
  *(undefined2 *)
   ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar6 + -0x62) = 0;
LAB_00411360:
  bVar7 = DAT_GameSynchronyState.currentGameMode == GM_SOLITARY;
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar6) = 0;
  if (bVar7) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar6) = 0;
    return;
  }
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar6) = 1;
  piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar6);
  *piVar1 = *piVar1 + 1;
  if ((char)DAT_BuildingDefinedData.field177_0x7e1c
            [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar6) / 2] < '\x01') {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar6) = 0;
  }
  *(int *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar6) =
       (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                  [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar6) / 2];
  return;
}

