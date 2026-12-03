
// ================= _HoldStrong::UI::Rendering::RenderBuildingMenu_Gallows @ 0043d850 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::Rendering::RenderBuildingMenu_Gallows(void)

{
  int yParam;
  char *textAddress;
  int xParam;
  TextAlignment alignment;
  BGR24 color;
  int fontSize;
  BOOLEnum keepOffsetX;
  int blendStrength;
  
  blendStrength = 0;
  keepOffsetX = FALSE;
  fontSize = 0x10;
  color = 0;
  alignment = TTA_LEFT;
  yParam = DAT_MenuHandlerState.y + 0x1d3;
  xParam = DAT_MenuHandlerState.x + 0x19;
                    /* added by script: "Gallows" */
  textAddress = Text::TextManager::getTextStringInGroupAtOffset
                          (&DAT_TextManagerObject,TEXT_IN_GALLOWS,0);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,textAddress,xParam,yParam,alignment,color,fontSize,keepOffsetX,
             blendStrength);
  return;
}


// ================= _HoldStrong::UI::Rendering::RenderBuildingMenu_Stocks @ 0043d890 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::Rendering::RenderBuildingMenu_Stocks(void)

{
  int yParam;
  char *textAddress;
  int xParam;
  TextAlignment alignment;
  BGR24 color;
  int fontSize;
  BOOLEnum keepOffsetX;
  int blendStrength;
  
  blendStrength = 0;
  keepOffsetX = FALSE;
  fontSize = 0x10;
  color = 0;
  alignment = TTA_LEFT;
  yParam = DAT_MenuHandlerState.y + 0x1d3;
  xParam = DAT_MenuHandlerState.x + 0x19;
                    /* added by script: "Stocks" */
  textAddress = Text::TextManager::getTextStringInGroupAtOffset
                          (&DAT_TextManagerObject,TEXT_IN_STOCKS,0);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,textAddress,xParam,yParam,alignment,color,fontSize,keepOffsetX,
             blendStrength);
  return;
}


// ================= _HoldStrong::UI::Rendering::RenderBuildingMenu_Maypole @ 0043d910 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::Rendering::RenderBuildingMenu_Maypole(void)

{
  int yParam;
  char *textAddress;
  int xParam;
  TextAlignment alignment;
  BGR24 color;
  int fontSize;
  BOOLEnum keepOffsetX;
  int blendStrength;
  
  blendStrength = 0;
  keepOffsetX = FALSE;
  fontSize = 0x10;
  color = 0;
  alignment = TTA_LEFT;
  yParam = DAT_MenuHandlerState.y + 0x1d3;
  xParam = DAT_MenuHandlerState.x + 0x19;
                    /* added by script: "Maypole" */
  textAddress = Text::TextManager::getTextStringInGroupAtOffset
                          (&DAT_TextManagerObject,TEXT_IN_MAYPOLE,0);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,textAddress,xParam,yParam,alignment,color,fontSize,keepOffsetX,
             blendStrength);
  return;
}


// ================= _HoldStrong::UI::Rendering::RenderBuildingMenu_Gardens @ 0043d950 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::Rendering::RenderBuildingMenu_Gardens(void)

{
  int yParam;
  char *textAddress;
  int xParam;
  TextAlignment alignment;
  BGR24 color;
  int fontSize;
  BOOLEnum keepOffsetX;
  int blendStrength;
  
  blendStrength = 0;
  keepOffsetX = FALSE;
  fontSize = 0x10;
  color = 0;
  alignment = TTA_LEFT;
  yParam = DAT_MenuHandlerState.y + 0x1d3;
  xParam = DAT_MenuHandlerState.x + 0x19;
                    /* added by script: "Gardens" */
  textAddress = Text::TextManager::getTextStringInGroupAtOffset
                          (&DAT_TextManagerObject,TEXT_BUBBLE_HELP_TEXT,0x7c);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,textAddress,xParam,yParam,alignment,color,fontSize,keepOffsetX,
             blendStrength);
  return;
}


// ================= _HoldStrong::UI::Rendering::RenderBuildingMenu_CessPit @ 0043d9d0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::Rendering::RenderBuildingMenu_CessPit(void)

{
  int yParam;
  char *textAddress;
  int xParam;
  TextAlignment alignment;
  BGR24 color;
  int fontSize;
  BOOLEnum keepOffsetX;
  int blendStrength;
  
  blendStrength = 0;
  keepOffsetX = FALSE;
  fontSize = 0x11;
  color = 0;
  alignment = TTA_LEFT;
  yParam = DAT_MenuHandlerState.y + 0x1d3;
  xParam = DAT_MenuHandlerState.x + 0x19;
                    /* added by script: "Cesspit" */
  textAddress = Text::TextManager::getTextStringInGroupAtOffset
                          (&DAT_TextManagerObject,TEXT_IN_CESS_PIT,0);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,textAddress,xParam,yParam,alignment,color,fontSize,keepOffsetX,
             blendStrength);
  return;
}


// ================= _HoldStrong::UI::Rendering::RenderBuildingMenu_BurningStake @ 0043da10 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::Rendering::RenderBuildingMenu_BurningStake(void)

{
  int yParam;
  char *textAddress;
  int xParam;
  TextAlignment alignment;
  BGR24 color;
  int fontSize;
  BOOLEnum keepOffsetX;
  int blendStrength;
  
  blendStrength = 0;
  keepOffsetX = FALSE;
  fontSize = 0x11;
  color = 0;
  alignment = TTA_LEFT;
  yParam = DAT_MenuHandlerState.y + 0x1d3;
  xParam = DAT_MenuHandlerState.x + 0x19;
                    /* added by script: "Burning stake" */
  textAddress = Text::TextManager::getTextStringInGroupAtOffset
                          (&DAT_TextManagerObject,TEXT_IN_BURNING_STAKE,0);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,textAddress,xParam,yParam,alignment,color,fontSize,keepOffsetX,
             blendStrength);
  return;
}


// ================= _HoldStrong::UI::Rendering::RenderBuildingMenu_Gibbet @ 0043da50 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::Rendering::RenderBuildingMenu_Gibbet(void)

{
  int yParam;
  char *textAddress;
  int xParam;
  TextAlignment alignment;
  BGR24 color;
  int fontSize;
  BOOLEnum keepOffsetX;
  int blendStrength;
  
  blendStrength = 0;
  keepOffsetX = FALSE;
  fontSize = 0x11;
  color = 0;
  alignment = TTA_LEFT;
  yParam = DAT_MenuHandlerState.y + 0x1d3;
  xParam = DAT_MenuHandlerState.x + 0x19;
                    /* added by script: "Gibbet" */
  textAddress = Text::TextManager::getTextStringInGroupAtOffset
                          (&DAT_TextManagerObject,TEXT_IN_GIBBET,0);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,textAddress,xParam,yParam,alignment,color,fontSize,keepOffsetX,
             blendStrength);
  return;
}


// ================= _HoldStrong::UI::Rendering::RenderBuildingMenu_Dungeon @ 0043da90 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::Rendering::RenderBuildingMenu_Dungeon(void)

{
  int yParam;
  char *textAddress;
  int xParam;
  TextAlignment alignment;
  BGR24 color;
  int fontSize;
  BOOLEnum keepOffsetX;
  int blendStrength;
  
  blendStrength = 0;
  keepOffsetX = FALSE;
  fontSize = 0x11;
  color = 0;
  alignment = TTA_LEFT;
  yParam = DAT_MenuHandlerState.y + 0x1d3;
  xParam = DAT_MenuHandlerState.x + 0x19;
                    /* added by script: "Dungeon" */
  textAddress = Text::TextManager::getTextStringInGroupAtOffset
                          (&DAT_TextManagerObject,TEXT_IN_DUNGEON,0);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,textAddress,xParam,yParam,alignment,color,fontSize,keepOffsetX,
             blendStrength);
  return;
}


// ================= _HoldStrong::UI::Rendering::RenderBuildingMenu_StretchingRack @ 0043dad0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::Rendering::RenderBuildingMenu_StretchingRack(void)

{
  int yParam;
  char *textAddress;
  int xParam;
  TextAlignment alignment;
  BGR24 color;
  int fontSize;
  BOOLEnum keepOffsetX;
  int blendStrength;
  
  blendStrength = 0;
  keepOffsetX = FALSE;
  fontSize = 0x11;
  color = 0;
  alignment = TTA_LEFT;
  yParam = DAT_MenuHandlerState.y + 0x1d3;
  xParam = DAT_MenuHandlerState.x + 0x19;
                    /* added by script: "Stretching rack" */
  textAddress = Text::TextManager::getTextStringInGroupAtOffset
                          (&DAT_TextManagerObject,TEXT_IN_STRETCHING_RACK,0);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,textAddress,xParam,yParam,alignment,color,fontSize,keepOffsetX,
             blendStrength);
  return;
}


// ================= _HoldStrong::UI::Rendering::RenderBuildingMenu_ChoppingBlock @ 0043db50 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::Rendering::RenderBuildingMenu_ChoppingBlock(void)

{
  int yParam;
  char *textAddress;
  int xParam;
  TextAlignment alignment;
  BGR24 color;
  int fontSize;
  BOOLEnum keepOffsetX;
  int blendStrength;
  
  blendStrength = 0;
  keepOffsetX = FALSE;
  fontSize = 0x11;
  color = 0;
  alignment = TTA_LEFT;
  yParam = DAT_MenuHandlerState.y + 0x1d3;
  xParam = DAT_MenuHandlerState.x + 0x19;
                    /* added by script: "Chopping block" */
  textAddress = Text::TextManager::getTextStringInGroupAtOffset
                          (&DAT_TextManagerObject,TEXT_IN_CHOPPING_BLOCK,0);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,textAddress,xParam,yParam,alignment,color,fontSize,keepOffsetX,
             blendStrength);
  return;
}


// ================= _HoldStrong::UI::Rendering::RenderBuildingMenu_DunkingStool @ 0043db90 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::UI::Rendering::RenderBuildingMenu_DunkingStool(void)

{
  int yParam;
  char *textAddress;
  int xParam;
  TextAlignment alignment;
  BGR24 color;
  int fontSize;
  BOOLEnum keepOffsetX;
  int blendStrength;
  
  blendStrength = 0;
  keepOffsetX = FALSE;
  fontSize = 0x11;
  color = 0;
  alignment = TTA_LEFT;
  yParam = DAT_MenuHandlerState.y + 0x1d3;
  xParam = DAT_MenuHandlerState.x + 0x19;
                    /* added by script: "Dunking stool" */
  textAddress = Text::TextManager::getTextStringInGroupAtOffset
                          (&DAT_TextManagerObject,TEXT_IN_DUNKING_STOOL,0);
  Text::TextManager::renderTextToScreen
            (&DAT_TextManagerObject,textAddress,xParam,yParam,alignment,color,fontSize,keepOffsetX,
             blendStrength);
  return;
}

