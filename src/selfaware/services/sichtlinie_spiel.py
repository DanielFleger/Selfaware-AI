"""Line of sight exactly as the game computes it (Daniel 22.11.2026 18:27: "die Spielberechnungen finden und dann extrapolieren fuer jedes
Gebaeude/Hoehe"). Port of the decompiled base-game code, line by line - no own rules:

  arrowShootingRelated      0x00404A10  free if the line is free shooter -> target OR target -> shooter
  computeLineOfSightDistance 0x00402E20 Bresenham in micro units (8 per tile), every 2nd step checked, blocked if the straight line
                                         between the two heights is lower than the tile height
  returnSomeHeight          0x004FF990  tile height = terrain + building height (table 0x005BB910 per building type, read from the
                                         running game) / tower-keep-gate height / height of a big rock
  getBuildingHeightForBuildingID 0x00409DB0
  acquireShootTarget        0x0054B0D0  shooter height = standing height + 30, target = standing height + 26
  recomputeUnitStandingHeight 0x0052F0D0 standing height on ground / wall / stairs / building / tower

Decompiled sources: data/research/entdeckung_17okt/dekomp_sichtlinie.c, data/research/sichtformel_20261122/*.c.
UCP3 changes none of these five functions (code_abgleich.json 04.11.2026); acquireShootTarget is changed at the range table and the
unit-type switch, not at the heights passed here.

The map is a small interface (Karte): logik(tile), geb(tile) -> building id, hoehe(tile), typ(building id) -> runtime type,
baum(tile) -> the size of the ROCK on this tile (treeTypeBasedValue1 of an organism with a number over 1999) or None: the name is
wrong, a tree stops no arrow (read again in 0x004FF990 on 26.12.2026). Tiles are (x, y) in tiles; positions are in micro units
(tile * 8 + 4 = middle).
"""

L_BAUM_ODER_SPERRE = 0x80  # (char)LogicLayer < 0: a rock or another obstacle, never a tree
L_MAUER = 0x100
L_ZINNE = 0x200
L_GEBAEUDE = 0x400
L_TREPPE = 0x800
L_TURM = 0x10000000  # keep / tower tiles: height from getBuildingHeightForBuildingID
EIGENES_BAUWERK = 0x400300  # wall, crenel, building, 0x400000: the shooter's own structure does not block at the start
DURCHSCHAUBAR_AM_START = 0x400200

# getBuildingHeightForBuildingID 0x00409DB0 (code switch, runtime building types)
TURM_HOEHE = {
    40: 0x40,
    41: 0x5C,
    42: 0xBE,
    45: 0x80,
    46: 0x80,
    74: 0x128,
    75: 0x94,
    76: 0xB4,
    77: 0xC0,
    78: 0xC0,
}
SIEGETOWER_PLACED = None  # 0x76 - type number not needed yet
MIT_ZUSCHLAG = {
    45,
    46,
    61,
    74,
    75,
    76,
    77,
    78,
}  # returnSomeHeight cases 0x2d,0x2e,0x3d,0x4a-0x4e: + 10
TURM_ARTEN = {
    40,
    41,
    42,
    43,
    44,
}  # cases 0x28-0x2c: height from getBuildingHeightForBuildingID, no + 10
JAEGERHUETTE = 7  # case 7 with param_2 != 0 (the line of sight passes 1): no building height
SCHUETZE_PLUS = 0x1E  # acquireShootTarget: shooter height + 30
ZIEL_PLUS = 0x1A  # target height + 26
HOCH = 0x36  # target + 54 < shooter: elevated shooter skips the first tiles


def feld_hoehe(k, tile, tabelle):
    """returnSomeHeight(tile, 1)."""
    lg = k.logik(tile)
    h = k.hoehe(tile)
    if lg & L_TURM:
        return h + TURM_HOEHE.get(k.typ(k.geb(tile)), 0)
    if not lg & L_GEBAEUDE:
        if (lg & L_BAUM_ODER_SPERRE) and not (lg & L_MAUER):
            b = k.baum(tile)
            if b is not None:
                if b > 0xC:
                    return h + 0x46
                if b > 8:
                    return h + 0x32
        return h
    t = k.typ(k.geb(tile))
    if t == JAEGERHUETTE:
        return h
    if t in TURM_ARTEN:
        return h + TURM_HOEHE.get(t, 0)
    if t in MIT_ZUSCHLAG:
        return h + TURM_HOEHE.get(t, 0) + 10
    return h + tabelle.get(t, 0)


def stand_hoehe(k, tile, tabelle=None):
    """recomputeUnitStandingHeight: (buildingHeight, terrainOrClimbHeight) of a unit standing on tile - the plain cases."""
    lg = k.logik(tile)
    g = k.geb(tile)
    if not lg & 0x10010D00:
        return 0, k.hoehe(tile)
    if lg & L_TREPPE:
        return 0xC, k.hoehe(tile)
    if lg & L_MAUER:
        return (4 if g == 0 else 0x28), k.hoehe(tile)
    if lg & L_GEBAEUDE:
        return 2, k.hoehe(tile)
    if lg & L_TURM:
        return TURM_HOEHE.get(k.typ(g), 0), k.hoehe(
            tile
        )  # terrainOrClimbHeight = building terrainHeightUnk (ungemessen: = Feld)
    return 0, k.hoehe(tile)


def _tile(m):
    return m >> 3  # (m + (m >> 31 & 7)) >> 3 - micro positions are never negative here


def linie(k, tabelle, x, y, h, tx, ty, th):
    """computeLineOfSightDistance(x, y, height, targetX, targetY, targetHeight, 0) - 0 = blocked, else steps."""
    schritte_hoch = 0
    rest_hoch = 0
    if th + HOCH < h:
        schritte_hoch = 100
        rest_hoch = 100
    start = (_tile(x), _tile(y))
    if k.logik(start) & L_TURM:
        h += 10
    eigen = k.geb(start) if k.geb(start) != 0 else 0xFFFF
    dy = abs(ty - y)
    dx = abs(tx - x)
    sx = 1 if x <= tx else -1
    sy = 1 if y <= ty else -1
    am_start = True  # bVar4
    getroffen = False  # bVar5
    hoehe_feld = 0  # local_30 / uVar8
    vorher = -1

    def pruefe(feld, weg, gesamt):
        nonlocal am_start, getroffen, hoehe_feld, vorher
        lg = k.logik(feld)
        if not lg & EIGENES_BAUWERK:
            am_start = False
        if vorher == feld:
            if getroffen and _div(weg * (th - h), gesamt) + h < hoehe_feld:
                return True
            return False
        getroffen = False
        if (lg & L_BAUM_ODER_SPERRE) or (
            eigen != k.geb(feld) and (not am_start or not lg & DURCHSCHAUBAR_AM_START)
        ):
            getroffen = True
            hoehe_feld = feld_hoehe(k, feld, tabelle)
            if _div(weg * (th - h), gesamt) + h < hoehe_feld:
                return True
        return False

    if dx == 0 and dy == 0:
        return 0
    if dx == 0 or dy == 0:
        n = min(schritte_hoch, 0x1C) // 2
        cx, cy, i = x, y, 0
        while True:
            if dx == 0:
                cy += sy
            else:
                cx += sx
            if i & 1:
                feld = (_tile(cx), _tile(cy))
                if n == 0:
                    weg = abs(cy - y) if dx == 0 else abs(cx - x)
                    if pruefe(feld, weg, dy if dx == 0 else dx):
                        return 0
                    vorher = feld
                else:
                    n -= 1
                    if not k.logik(feld) & EIGENES_BAUWERK:
                        am_start = False
                    vorher = feld
            if cx == tx and cy == ty:
                return i
            i += 1
            if i > 999:
                return i
    if dy <= dx:
        haupt, neben, hs, ns = dx, dy, sx, sy
    else:
        haupt, neben, hs, ns = dy, dx, sy, sx
    if th < h and schritte_hoch != 0:
        # is something near the target higher than the target? then only 0x1c/2 steps are skipped instead of 50
        n = min(((haupt >> 3) - 1), 4)
        if n > 1:
            for j in range(1, n):
                if dy <= dx:
                    f = (_tile(tx) - sx * j, _tile(ty))
                else:
                    f = (_tile(tx), _tile(ty) - sy * j)
                if th < feld_hoehe(k, f, tabelle):
                    schritte_hoch = 0x1C
                    rest_hoch = 0x1C
    n = (schritte_hoch if dy <= dx else rest_hoch) // 2
    fehler = 2 * neben - haupt
    a, b = (x, y) if dy <= dx else (y, x)
    a0 = a
    i = 0
    while True:
        a += hs
        if fehler > 0:
            b += ns
            fehler += 2 * neben - 2 * haupt
        else:
            fehler += 2 * neben
        cx, cy = (a, b) if dy <= dx else (b, a)
        if i & 1:
            feld = (_tile(cx), _tile(cy))
            if n == 0:
                if pruefe(feld, abs(a - a0), haupt):
                    return 0
            else:
                n -= 1
                if not k.logik(feld) & EIGENES_BAUWERK:
                    am_start = False
            vorher = feld
        if cx == tx and cy == ty:
            return i
        i += 1
        if i > 999:
            return i


def _div(a, b):
    """C integer division (towards zero) - Python // rounds down."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def schuss_frei(k, tabelle, schuetze, ziel):
    """arrowShootingRelated with the heights acquireShootTarget passes. schuetze/ziel: (micro x, micro y, tile) - the tile is the one
    the unit stands on. True = the game lets the shooter shoot."""
    bh, th_ = stand_hoehe(k, schuetze[2], tabelle)
    hs = bh + th_ + SCHUETZE_PLUS
    bz, tz = stand_hoehe(k, ziel[2], tabelle)
    hz = bz + ZIEL_PLUS + tz
    if linie(k, tabelle, schuetze[0], schuetze[1], hs, ziel[0], ziel[1], hz):
        return True
    return bool(linie(k, tabelle, ziel[0], ziel[1], hz, schuetze[0], schuetze[1], hs))
