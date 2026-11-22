// ================= getBuildingHeightForBuildingID @ 00409db0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

undefined4 _HoldStrong::Map::Buildings::BuildingsState::getBuildingHeightForBuildingID(int param_1)

{
  switch(DAT_BuildingsState.buildings[param_1].buildingType) {
  case BT_MANORHOUSE:
    return 0x40;
  case BT_STONEKEEP:
    return 0x5c;
  case BT_STRONGHOLD:
    return 0xbe;
  default:
    return 0;
  case BT_GATEHOUSELARGE:
  case BT_GATEHOUSESMALL:
    return 0x80;
  case BT_SIEGETOWER_PLACED:
    return 0x76;
  case BT_TOWER1:
    return 0x128;
  case BT_TOWER2:
    return 0x94;
  case BT_TOWER3:
    return 0xb4;
  case BT_TOWER4:
  case BT_TOWER5:
    return 0xc0;
  }
}



