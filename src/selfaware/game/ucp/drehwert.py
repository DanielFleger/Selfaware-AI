# -*- coding: utf-8 -*-
"""Bildwert beim Bauen, wie ihn der Mausklick setzt (B-144, im Altstand B-271).

Befehl 28 traegt den Wert in buildings[].buildingVariation ein. 15 heisst: normal zeichnen. Jeder andere Wert verschiebt das
Bild normaler Gebaeude je nach Kartendrehung (updateBuildingGraphicsLayer): In der Standardansicht stimmt es, in den anderen
drei Drehungen zieht das Spiel fremde Bilder. Eigene Werte haben nur Tore und Zugbruecke
(MenuItemActionHandler_InGameMenu_TriggerPlaceBuildingCommand). Am Eingang aendert 15 statt 0 nichts
(setBuildingInitialEntryTileTry rechnet fuer beide Richtung 4).
"""

NORMAL = 15  # OpenSHC MO_NONE (0x0F): zero sprite offset in all 4 map orientations
FREISTEHENDE_WERKSTATT = 8  # OpenSHC CD_UPPER_LIMIT: matches aiPlaceAIVBuilding.cpp:201-206
WERKSTAETTEN_AN_MAUER = frozenset({50, 75, 76, 82, 83, 84, 85})  # Fletcher..Tanner
EIGENER_WERT = {
    101: 0x50,
    102: 0x50,
    105: 0,  # Zugbruecke: Beim Klick rechnet checkDrawbridgePlacement die Richtung aus dem Torhaus, ohne Torhaus bleibt 0
    140: 0,
    141: 2,
    142: 4,
    143: 6,  # M_MAPPER_GATE_WOOD1A bis 1D
    144: 0x51,
    145: 0x50,
    146: 0x51,
    147: 0x50,  # M_MAPPER_GATE_STONE1A, 1B, 2A, 2B
}


def drehwert(mapper, richtung=None):
    """Return engine-valid Command-28 orientation for `mapper` (fixes rotated-map texture corruption #443)."""
    if mapper in (101, 102):
        return richtung if richtung in (0x50, 0x51) else EIGENER_WERT[mapper]
    if mapper == 105:
        return richtung if richtung in (0, 2, 4, 6) else 0
    if mapper in EIGENER_WERT:
        return EIGENER_WERT[mapper]
    if mapper in WERKSTAETTEN_AN_MAUER:
        return FREISTEHENDE_WERKSTATT
    return NORMAL
