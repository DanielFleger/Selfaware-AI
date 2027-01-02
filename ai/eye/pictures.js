// The match in the game's own pictures: what eye.lua reads out of the game's memory (or saved.py out of a saved game), put together as
// the game does it. source of every rule here: OpenSHC, Rendering/ViewportRenderState (renderMap, renderGmOverlayBuilding,
// renderBuildingAnimation, updateWaterAnimationFrames) and Map/TileMapState (updateBuildingGraphicsLayer,
// updateShowHiLayerOrResetChangedLayer). Three parts: Sight holds one view and says which picture goes where, Files takes the pictures out
// of the game's files, Screen puts them on a canvas. The page (scene.html) has the switches.
'use strict';

// where the fields of a record stand. source: ai/catalog/memory.json, the same names; of a thing: Entity.hpp
const AT = {
  unit: {gfxNumber: 0x4, spriteID: 0xc, calculatedOwnerPlayerIndex: 0x10, orientationRelatedPositionX: 0x26, orientationRelatedPositionY: 0x28, spriteOriginX: 0x2a, spriteOriginY: 0x2c,
    facingDirectionMapOrientationCorrected: 0x54, field_0x5a: 0x5a, climbDrawXOffset: 0x5c, renderBatchMode: 0x64, negativeHeight: 0x70, overlayImageID: 0x74, imageID2: 0x78, overlaySpriteID: 0x7e,
    displayColorPlayerID: 0x80, loweredViewHeightOffset: 0x83, offsetGraphicsHeight: 0x84, gfxYOffset: 0x86, overlayImageYOffset: 0x88, imageID2YOffset_OR_trailImageID: 0x8a, logicalState: 0x8c, unitType: 0x8e,
    owner: 0x96, terrainOrClimbHeight: 0xba, buildingHeight: 0xbc, tile: 0xd4, state: 0x2c0, graphicSize: 0x2ae, disappearFadeAlphaCountdown: 0x32e, isHidden: 0x358, uid: 0x98},
  building: {spriteID: 0x0, spriteSheetID: 0x4, renderColorPlayerID: 0x8, spriteOffetX: 0xc, spriteOffetY: 0xe, animationFrame: 0x1c, spriteID2: 0x22, renderAnimation: 0x26, displayOwnerFlag: 0x34,
    extraAnimationSprite1: 0x38, overlayImageID: 0x84, buildingIsVisuallyActive: 0x9e, visuallyActiveSpriteID: 0xa0, keepSpriteVariantOffset: 0xa8, gfxOffset: 0xac, gfxOffset2: 0xb4, gfxOffset3: 0xb8,
    tickRelatedVisuallyActiveIndicator: 0xbc, renderBlendStrength: 0xbe, logicalState: 0xd0, buildingType: 0xd2, uid: 0xd8, x: 0xee, y: 0xf0, buildingVariation: 0x102, state: 0x118,
    extraAnimationState1: 0x11a, tileRefs: 0x1c8, smelterBlendStrength: 0x292, drawBridgeState1: 0x294},
  tree: {spriteFrame: 0x0, treeGmID: 0x4, appleTreeColorVariation: 0x8, gmOriginX: 0xc, gmOriginY: 0xe, state: 0x44, uid: 0x4c, tile: 0x68, stage: 0x80, treeType: 0x46},
  thing: {picture: 0x0, gm: 0x6, colour: 0x8, x: 0xc, y: 0xe, originX: 0x18, originY: 0x1a, picture2: 0x20, state: 0x28, kind: 0x2a, height: 0x3c, tile: 0x4c, hit: 0x6c, blend: 0xb0},
};
const TILES = 80400, WIDE = 30;  // a tile's diamond is 30 wide and 16 high, and the next one begins 32 to the right
// source: Logic1.hpp and MiscDisplay.hpp
const SEA = 1, OUT = 0x30, PITCH = 8, ROCKY = 0x80, WALL = 0x100, CRENEL = 0x200, STAIRS = 0x800, PLANNED = 0x4000, EARTH = 0x8000, RIVER = 0x100000, MERLON = 0x400000, MARSH = 0x20000000, MOAT = 0x40000000, OIL = 0x80000000;
const MAIN = 4, OVERLAY = 8, LATER = 0x10, DEEP = 0x800, GATE_UP = 0x20, EDGES = 0x3c0, RUBBLE = 0x2000;
// how long a picture of the water stays, in milliseconds. source: ViewportRenderState.cpp, its constructor
// these keep their picture in the lowered view: mercenaries, barracks, stockpiles, drawbridge, outposts. source: updateBuildingGraphicsLayer
const NOT_LOWER = new Set([8, 9, 10, 21, 49, 106, 107]);
const GATES = new Set([45, 46, 47]);
const CROW = 28, GULL = 29;  // source: EntityType.hpp
const WATER = {16: 80, 32: 100, 36: 160, slow: 180};
const gm = {cliffs: 9, land3: 12, smoke: 23, data: 38, castle: 54, rocks: 56, cracks: 136, flags: 76, whole: 157, sea: 166, goods: 28, shields: 104, small: 189, crusader: 201, info: 202, brazier: 138, heads: 187, cow: 135, floats: 16, fire: [118, 134, 141, 144]};

// what belongs on top of a building: [which of its pictures, file, x, y, colour or how it is blended]. 1-4: extraAnimationSprite, 11-20:
// extraOverlayImage1-10, 0: overlayImageID. source: renderGmOverlayBuilding, one list for each kind of building
const f = (x, y) => [0, gm.small, x, y];
const ON_TOP = {
  3: [f(-39, -103), [1, 'own', -35, -57], [2, 'own', -56, -70]],
  22: [f(-69, -149), ...[1, 2, 3, 4].map(n => [n, 171, 'x', 'y'])],
  97: [[1, 181, -35, -76]],
  28: [f(3, -125), [1, 113, -35, -62], [2, 113, -35, p => p > 122 ? -102 : -100]],
  20: [f(-38, -60), [1, 25, 12, -140], [2, 25, -49, -136], [3, 25, -32, -107], [4, 25, -95, -111]],
  49: [[1, 54, 7, -124], [4, 54, -51, -126]],
  6: [f(12, -80)],
  7: [f(-37, -86), [1, 90, -35, -60]],
  34: [f(-38, -114), [1, 26, -78, -259], [2, 26, -78, -259, 'busy'], [3, 26, -78, -208], [4, 26, -89, -292]],
  17: [f(-37, -123), [1, 66, -20, -95], [2, 23, -4, -140, 16]],
  18: [f(-37, -123), [1, 51, -60, -68], [2, 23, 7, -124, 16]],
  13: [f(-37, -123), [1, 58, -35, -73], [2, 23, 3, -124, 16]],
  14: [f(-37, -128)], 16: [f(-37, -128)], 12: [f(-37, -130)], 15: [f(-37, -137)],
  30: [f(-55, -109)], 31: [f(-55, -109)], 32: [f(-55, -109)],
  33: [f(-55, -109), [1, 88, -35, -81, 'blend'], [2, 88, -35, -81, 'blend'], [3, 88, -35, -81], [4, 88, -35, -81]],
  35: [f(-18, -99), [4, 98, p => p < 38 ? -80 : -103, p => p < 38 ? -107 : -100], [3, 98, p => p < 38 ? -58 : -81, p => p < 38 ? -96 : -83], [2, 98, p => p < 38 ? -36 : -55, p => p < 38 ? -85 : -74], [1, 98, p => p < 38 ? -14 : -33, p => p < 38 ? -74 : -63]],
  41: [[1, 54, -96, -143]], 42: [[1, 54, -159, -298]],
  45: [[1, 54, -7, -193], [2, 54, -96, -193], [3, 54, 3, -91], [4, 54, -51, -91], [11, 137, 17, -94], [12, 137, -86, -94]],
  46: [[1, 54, 5, -178], [2, 54, -64, -177], [3, 54, -13, -83], [4, 54, -35, -83], [11, 137, 0, -88], [12, 137, -70, -88]],
  47: [[1, 54, 3, -110], [2, 54, -32, -106], [3, 54, -32, -70], [4, 54, 8, -71], [11, 54, 17, -55], [12, 54, -21, -55]],
  74: [[1, 54, -33, -320], [12, 54, -34, -379]],
  75: [[1, 54, -48, -194], [3, 54, -41, -147], [11, 54, -2, -140]],
  76: [[1, 54, -63, -225], [3, 54, -41, -150], [11, 54, 13, -147]],
  77: [[1, 54, -77, -246], [3, 54, -57, -154], [11, 54, 15, -150], [12, 54, -77, -315], [13, 54, -77, -276]],
  78: [[1, 54, -76, -260], [3, 54, -50, -157], [11, 54, 16, -151]],
  26: [f(-39, -106)], 36: [f(-38, -124)], 37: [f(-9, -151)], 38: [f(-13, -202)], 23: [f(5, -177)], 24: [f(-51, -114)], 25: [f(-54, -119)], 8: [f(-37, -107)], 9: [f(-37, -117)],
};
// the doors of a tower to the wall beside it, and the cracks of what was hit (extraOverlayImage5-9, flagSlot, overlayImageID, extraOverlayImage10).
// source: renderBuildingStatusIconsAndCracks
const DOORS = {75: [[2, 54, -36, -120], [4, 54, 32, -113]], 76: [[2, 54, -36, -119], [4, 54, 46, -119]], 77: [[2, 54, -52, -130], [4, 54, 48, -125]], 78: [[2, 54, -51, -130], [4, 54, 49, -124]]};
const CRACKS = {
  45: [-79, -76, -36, -102, -43, -41, -64, -118, 36, -102, 53, -59, 72, -87, 79, -115],
  46: [-20, -88, -47, -84, -17, -32, 23, -103, 15, -39, 56, -45, 25, -76, -58, -124],
  74: [-15, -66, 13, -178, -9, -252, 0, -108, -13, -189, 15, -217, 8, -49, 11, -90],
  75: [-9, -59, 49, -45, -43, -36, 25, -69, -38, -85, 22, -36, -16, -22, 50, -94],
  76: [57, -96, -19, -22, -35, -131, 25, -129, 49, -47, -46, -96, -16, -106, 32, -91],
  77: [-65, -159, 37, -97, 75, -65, -65, -69, -38, -115, -19, -59, 54, -139, 66, -110],
  78: [51, -127, 4, -91, -41, -122, -33, -69, 40, -89, 22, -55, -22, -132, 58, -66],
};
const CRACKED = [15, 16, 17, 18, 19, 'flag', 0, 20];
const LOW_WITHOUT = new Set([41, 42, 74, 75, 76, 77, 78]);  // in the lowered view nothing stands on these
const GRANARY = [1, 3, 12, 16, 2, 4, 14, 19, 11, 13, 17, 0, 15, 18, 'flag', 20];  // which picture lies on which of its 16 tiles
const ARMOURY = {5: 11, 7: 13, 13: 19, 15: 0};  // tile -> picture, with the map not turned
const slot = n => n === 'flag' ? 0x80 : n === 0 ? AT.building.overlayImageID : n < 10 ? 0x34 + 4 * n : n === 20 ? 0x88 : 0x5c + 4 * (n - 11);

// ---- one view: what is where. paint() tells `put` every picture from the back to the front
class Sight {
  // `tables`: the game's own, from pictures.py
  constructor(tables) { this.tables = tables; this.numbers = ''; this.first = null; this.kept = {u: new Map(), b: new Map(), t: new Map()}; }
  // the eye's three files, each with its length before it; the one that has not changed is empty. Says whether there is something to draw
  take(buffer) {
    const view = new DataView(buffer), parts = []; let p = 0;
    while (p < buffer.byteLength) { const n = view.getUint32(p, true); parts.push([p + 4, n]); p += 4 + n; }
    const [all, land, pics] = parts, head = (at, n) => view.getUint32(at + 4 * n, true);
    const [units, unitSize, houses, houseSize] = [5, 6, 7, 8].map(n => head(all[0], n)), [landNumber, born, trees, treeSize, things, thingSize, picsNumber] = [9, 10, 11, 12, 13, 14, 15].map(n => head(all[0], n));
    this.number = head(all[0], 1); this.tick = head(all[0], 2); this.match = head(all[0], 3) === 14;
    let at = all[0] + 64; const some = (many, size) => { const view = new DataView(buffer, at, many * size); at += many * size; return {view, many, size}; };
    this.units = some(units, unitSize); this.houses = some(houses, houseSize); this.trees = some(trees, treeSize); this.things = some(things, thingSize);
    const layers = ([from, length], names) => {
      if (!length) return;
      const many = head(from, 3); let at = from + 64 + 4 * many;
      for (let n = 0; n < many; n++) { const size = head(from, 16 + n), name = names[n]; if (name) this[name[0]] = new name[1](buffer.slice(at, at + size)); at += size; }
    };
    layers(land, [['rows', Int32Array], ['logic', Uint32Array], ['growth', Uint8Array], ['site', Uint16Array], ['height', Uint8Array], ['wallOwners', Uint8Array], ['damage', Uint8Array]]);
    layers(pics, [['first', Int32Array], ['lifts', Int32Array], ['looked', Int32Array], ['gfx', Uint16Array], ['edge', Uint16Array], ['side', Uint16Array], ['wallSide', Uint16Array], ['random', Uint16Array], ['organism', Int16Array],
      ['sideRows', Uint8Array], ['misc', Uint16Array], ['rocks', Int16Array], ['colours', Int32Array]]);
    if (pics[1] || !this.gmOf) this.index();
    this.numbers = born + ' ' + landNumber + ' ' + picsNumber;
    this.sort();
    return this.ready;
  }
  get ready() { return !!this.first && !!this.rows && this.match; }
  forget() { for (const kept of Object.values(this.kept)) kept.clear(); }
  get turned() { return this.looked ? this.looked[0] : 0; }
  get lowered() { return this.looked ? this.looked[10] === 0 : false; }  // the player himself has the game's view lowered
  get flattened() { return this.looked ? this.looked[11] !== 0 : false; }
  index() {  // which file each number belongs to
    if (!this.first) return;
    this.gmOf = new Uint8Array(65536);
    for (let g = 1; g < 240; g++) { const from = this.first[g], next = this.first.slice(g + 1).find(n => n > from) || 65536; if (from > 0) this.gmOf.fill(g, from, next); }
    const c = this.colours;  // a place has the colour the lobby gave it; the game itself swaps 1 and 4. source: renderUnitAnimation
    this.colourOf = place => { const p = place === 1 ? 4 : place === 4 ? 1 : place, own = c && c.some(n => n) ? c[p] : [0, 1, 3, 4, 2, 6, 5, 7, 8][p]; return own === undefined ? p : own; };
  }
  // everybody and everything in a list for the tile it is drawn with
  sort() {
    const of = (list, field, there) => {
      const head = new Int32Array(TILES), next = new Int32Array(list.many + 1), v = list.view;
      for (let n = list.many; n > 0; n--) { const at = (n - 1) * list.size; if (!there(v, at)) continue; const t = v.getInt32(at + field, true); if (t > 0 && t < TILES) { next[n] = head[t]; head[t] = n; } }
      return {head, next};
    };
    this.unitOn = of(this.units, AT.unit.tile, (v, at) => v.getInt16(at + AT.unit.logicalState, true) && !v.getInt16(at + AT.unit.isHidden, true));  // who is inside something lies on no tile. source: commitUnitLocation
    this.treeOn = of(this.trees, AT.tree.tile, (v, at) => v.getInt16(at + AT.tree.state, true));
    this.thingOn = of(this.things, AT.thing.tile, (v, at) => v.getInt16(at + AT.thing.state, true) && v.getInt32(at + AT.thing.picture, true));
  }
  tile(x, y) { return this.rows[3 * y + 2] + x; }
  lift(n, how) { const h = this.height[n]; return how.flat ? 8 : how.low ? (h >> 2) + 1 : h; }
  // how far up a tile is drawn, in pixels of the game
  up(x, y, how) { const n = x < 0 || y < 0 || x > 399 || y > 399 || x < this.rows[3 * y] ? -1 : this.tile(x, y); return n < 0 || n >= TILES || this.logic[n] & SEA ? 0 : this.lift(n, how); }
  // how far up somebody's feet are drawn: on a roof higher than his tile
  feet(nr, how) {
    const at = (nr - 1) * this.units.size, v = this.units.view, U = AT.unit, h = name => v.getInt16(at + U[name], true), n = v.getInt32(at + U.tile, true);
    if (nr > this.units.many || n <= 0 || n >= TILES) return 0;
    return how.flat || how.low || this.lowered ? this.lift(n, how) : v.getUint8(at + U.loweredViewHeightOffset) + h('terrainOrClimbHeight') + h('buildingHeight') - h('offsetGraphicsHeight') - v.getInt8(at + U.negativeHeight);
  }
  // which tile is seen at a place of the flat map: the one furthest in front whose lifted diamond covers it
  tileAt(a, b, how) {
    const x = Math.round(a), y = Math.round(b);
    for (let k = 20; k > 0; k--) for (const [i, j] of [[x + k, y + k], [x + k, y + k - 1], [x + k - 1, y + k]]) { const up = this.up(i, j, how) / 16; if (Math.round(a + up) === i && Math.round(b + up) === j) return [i, j]; }
    return [x, y];
  }
  // the picture a moving one keeps while its kind is switched off: the first that was seen since it does what it does
  still(list, nr, sign, now) { const kept = this.kept[list].get(nr); if (kept && kept.sign === sign) return kept.now; this.kept[list].set(nr, {sign, now}); return now; }

  // the number of a tile's picture, or 0. source: renderMap, its first pass
  ground(n, how, water) {
    const logic = this.logic[n], misc = this.misc[n], site = this.site[n], r = this.random[n]; let g = this.gfx[n];
    if (logic & SEA) {
      const lot = r & 15, slow = water[36], sea = this.first[gm.sea];
      if (this.growth[n] & 8) return g + (water[16] + lot) % 16;
      if (misc & 0x80) return g + this.tables.waves[(slow + (lot >> 1)) % 12];
      if (misc & 0x40) { const k = [1500, 1506, 1518].indexOf(g - sea), frame = (slow + (r & 127)) % 32; return k < 0 ? g : frame < 18 ? g + frame % [6, 12, 18][k] : sea + 1488 + this.tables.waves[frame % 12]; }
      return misc & 0x100 ? g + this.tables.shore[water[32]] * 34 : g;
    }
    if (logic & RIVER) {
      const kind = this.growth[n], w = this.wallSide[n];
      return kind & 200 ? g + (w + water[16]) % 16 : kind & 7 ? g + (w + (water[16] >> 1)) % 8 : kind & 16 ? g + (w + water[16]) % 16 : kind & 32 ? g + ((w >> 10) + (water[16] >> 1)) % 8 : g;
    }
    if (logic === OIL + MARSH + EARTH) { const k = r & 7, table = this.tables[k === 0 ? 'marsh_a' : k === 1 ? 'marsh_b' : 'marsh_c'], last = k < 2 ? 511 : k === 4 || k === 5 ? 255 : 127; return g + table[(this.wallSide[n] + water.slow) % last]; }
    if (!how.flat) return how.low && site && !this.lowered ? this.lower(g, site) : g;
    const whole = this.first[gm.whole], stone = id => this.first[id] + this.tables.stones[(r & 3) + 1] - 1;
    if (!site || logic & MOAT) {
      if (logic & WALL) {
        if (logic & STAIRS) return whole + (g === this.first[gm.land3] + 134 || g === this.first[gm.land3] + 136 ? 42 : 40);
        if (this.damage[n]) return whole + 44 + (r & 1);
        return logic & CRENEL ? whole + 36 + (r & 3) : g;
      }
      if (logic & ROCKY) { const o = this.organism[n]; if (o < 2000) return stone(gm.rocks); const rock = (o - 2000) * 16; return this.rocks[rock + 11] > 1 ? stone(this.rocks[rock + 7]) : g; }
      return g;
    }
    const kind = this.houses.view.getInt16((site - 1) * this.houses.size + AT.building.buildingType, true), flat = this.tables.flat[kind];
    if (flat === 3) return whole + ({3: 24, 7: 26, 33: 28}[kind] || 30) + (misc & MAIN ? 1 : 0);
    return flat >= 0 ? whole + (r & 3) + ((site & 1) + flat * 2) * 4 : g;
  }
  // a building's low picture in place of its high one. source: updateBuildingGraphicsLayer
  lower(g, site) {
    const v = this.houses.view, at = (site - 1) * this.houses.size, i = name => v.getInt32(at + AT.building[name], true), A = AT.building;
    if (site > this.houses.many || !i('gfxOffset')) return g;
    const kind = v.getInt16(at + A.buildingType, true), turn = v.getInt16(at + A.buildingVariation, true), high = i('spriteID');
    if (kind >= 45 && kind <= 47) return g + (turn === 80 ? i('gfxOffset') - high : i('gfxOffset3') - i('gfxOffset2'));
    if (kind === 40 || kind === 73) return g + i('gfxOffset') - high;
    if (kind === 71 || kind === 72) return g + i('gfxOffset') - i('keepSpriteVariantOffset') - high;
    if (NOT_LOWER.has(kind) || turn !== 15) return g;
    return g + i('gfxOffset') - (v.getInt16(at + A.buildingIsVisuallyActive, true) ? i('visuallyActiveSpriteID') : i('keepSpriteVariantOffset') + high);
  }

  // `how`: {flat, low, trees, water, houses, people: whether these move, green: whether trees are drawn at all, shown: the places whose people are drawn, box: [left, top, right, bottom] in the pixels of the whole map, the
  // middle of tile 0/0 at 0/0}. `files` says what a picture measures. put(file, picture from 0, colours, x, y, {rows, blend, part, side, mask, id})
  paint(how, now, files, put) {
    const frame = (n, ms) => how.water ? Math.floor(now / ms) % n : 0, water = {16: frame(16, WATER[16]), 32: frame(32, WATER[32]), 36: frame(36, WATER[36]), slow: frame(1 << 20, WATER.slow)};
    const [left, top, right, bottom] = how.box, later = [[], [], [], [], [], []], H = this.houses, HA = AT.building, first = this.first;
    const row0 = Math.max(199, Math.floor((top - 16) / 8)), row1 = Math.min(599, Math.ceil((bottom + 320) / 8));
    const delay = (rows, ...what) => later[(this.row + rows) % 6].push(what);
    const value = (number, part, x, y, more) => { const g = this.gmOf[number]; if (g) put(g, number - first[g], 0, x, y, {...more, part}); };
    let tops = [];
    for (let row = row0; row <= row1 + 5; row++) {
      tops = tops.filter(top => top[0] > row - 5);  // those who stand on a roof are drawn five rows later, so they stay on top
      this.row = row;
      for (const what of later[row % 6].splice(0)) put(...what);
      if (row > row1) continue;
      // the tiles of a row from left to right: x grows, y falls
      const x0 = Math.max(0, row - 399, Math.ceil(row / 2 + (left - 20) / 32)), x1 = Math.min(399, row, Math.floor(row / 2 + (right + 20) / 32)), Y0 = row * 8 - 8;
      for (let pass = 0; pass < 2; pass++) for (let x = x0; x <= x1; x++) {
        const y = row - x, n = this.rows[3 * y + 2] + x;
        if (x < this.rows[3 * y] || n < 0 || n >= TILES || this.logic[n] & OUT) continue;
        const logic = this.logic[n], misc = this.misc[n], site = this.site[n], X = (x - y) * 16 - 15;
        if (pass && !site) continue;
        const high = this.height[n], up = misc & GATE_UP && !how.flat ? 90 : 0, sea = logic & SEA, bridge = high + (logic & PITCH && !(misc & RUBBLE) && !how.flat ? 4 : 0);
        const lift = sea ? 0 : how.flat ? 8 : this.shown(logic & CRENEL && misc & EDGES ? Math.max(0, high - 8) : bridge, how), Y = Y0 + up - lift, id = site ? 'b' + site : null;
        const picture = this.ground(n, how, water);
        if (pass) {
          value(picture, 'top', X, Y, {id}); tops.push([row, site, picture, X, Y, x, y]);
          const at = (site - 1) * H.size; if (site > H.many) continue;
          if (!how.flat || this.tables.flat[H.view.getInt16(at + HA.buildingType, true)] < 0) this.onHouse(n, site, at, misc, X, Y, Y0 + up, how, put, files);
          // the front of a gate and the door of a tower reach over what stands before them: that is put on top again
          const kind = H.view.getInt16(at + HA.buildingType, true);
          if (GATES.has(kind) && misc & OVERLAY || DOORS[kind] && misc & MAIN) for (const [, its, top, a, b, tx, ty] of tops) if (its !== site && (tx > x || ty > y) && Math.abs(X - a) <= 128) value(top, 'top', a, b, {id: 'b' + its});
          continue;
        }
        const rows = how.flat || sea ? 0 : how.low ? lift : this.sideRows[n];
        if (rows !== 255 || how.low) value(picture, 'tile', X, Y, {id});
        else if (site && this.base) value(this.base.gfx[n], 'tile', X, Y0 - this.base.height[n], {});
        const plan = logic & PLANNED;
        if (plan) put(gm.floats, 56, 0, X, Y, {blend: 24});
        if (!site && !plan) value(picture, 'top', X, Y, {});
        // where a wall joins the next one
        if (!(logic & (SEA | CRENEL)) && !site && misc & EDGES && !how.flat) {
          const edge = this.edge[n], w = this.wallSide[n], low = w - (how.low ? (w >> 2) + 1 : w), y = Y0 + up + low;
          if (misc & 0x40) put(gm.castle, edge - 1, 0, X, y - w + 7, {});
          else if (misc & 0x80) { const its = files.size(gm.castle, edge - 1); if (its) put(gm.castle, edge - 1, 0, X, y - w - its.h + 98, {rows: its.h - low}); }
          else if (misc & 0x100) put(gm.castle, edge - 1, 0, X + 16, y - w, {});
          else if (misc & 0x200) put(gm.castle, edge - 1, 0, X, y - w - 1, {});
        }
        for (let u = this.unitOn.head[n]; u; u = this.unitOn.next[u]) this.person(u, X, Y0, lift, misc, how, put, delay);
        for (let t = this.thingOn.head[n]; t; t = this.thingOn.next[t]) this.thing(t, n, X, Y0, lift, how, put, delay);
        if (how.green !== false && !how.flat && !how.low && !this.flattened && !this.lowered) for (let t = this.treeOn.head[n]; t; t = this.treeOn.next[t]) {
          const v = this.trees.view, at = (t - 1) * this.trees.size, T = AT.tree, g = v.getInt16(at + T.treeGmID, true); let p = v.getInt32(at + T.spriteFrame, true);
          if (!how.trees) p = this.still('t', t, v.getInt32(at + T.uid, true) + '.' + v.getInt32(at + T.stage, true) + '.' + g + '.' + v.getInt16(at + T.state, true), p);
          const c = v.getInt32(at + T.appleTreeColorVariation, true);
          if (g > 0 && p > 0) put(g, p - 1, c === 1 ? 4 : c === 4 ? 1 : c, X - v.getInt16(at + T.gmOriginX, true) + 14, Y0 - lift - v.getInt16(at + T.gmOriginY, true) + 6, {id: 't' + t});
        }
        if (rows > 0 && rows < 255) {
          let side = logic & WALL ? this.wallSide[n] : this.side[n];
          if (logic & RIVER && !(logic & WALL)) { if (side === 32) side = first[gm.cliffs] + 31; else { side += water[16]; if (side >= 51) side -= 16; side += first[gm.cliffs] - 1; } }
          // of a tile whose neighbour is as high only the free half is seen: 1 right, 2 left, 3 the two dots in the middle. source: BlitMapImageWithVerticalClip and ...AndYOffset
          const half = misc & 3, from = misc & DEEP && !(logic & (WALL | RIVER)) ? 160 - lift - (half === 3 ? 8 : 0) : 0;
          value(side, 'side', X, Y + 9, {rows, half, from, id});
        }
      }
    }
  }
  shown(height, how) { return how.low ? (height >> 2) + 1 : height; }

  // source: renderMap, BEGIN RENDER UNITS
  person(nr, X, Y, lift, misc, how, put, delay) {
    const v = this.units.view, at = (nr - 1) * this.units.size, U = AT.unit, h = name => v.getInt16(at + U[name], true), i = name => v.getInt32(at + U[name], true), g = h('spriteID'), id = 'u' + nr;
    let p = i('gfxNumber'); if (g <= 0 || p <= 0 || how.shown && !how.shown.has(h('owner'))) return;
    const does = () => [i('uid'), g, h('state'), h('facingDirectionMapOrientationCorrected')].join('.');
    if (!how.people) p = this.still('u', nr, does(), p);
    const neg = v.getInt8(at + U.negativeHeight), house = h('buildingHeight'), colours = h('field_0x5a') ? this.colourOf(9) : this.colourOf(i('calculatedOwnerPlayerIndex'));
    const over = how.flat ? neg - house + 8 : how.low || this.lowered ? lift : v.getUint8(at + U.loweredViewHeightOffset) + h('terrainOrClimbHeight');
    const px = X + h('orientationRelatedPositionX') + i('climbDrawXOffset') - h('spriteOriginX'), py = Y + h('orientationRelatedPositionY') - over - h('spriteOriginY') + neg + h('offsetGraphicsHeight') - house;
    const rows = neg ? h('spriteOriginY') - neg + 8 : undefined, blend = v.getInt8(at + U.disappearFadeAlphaCountdown), mode = i('renderBatchMode');
    const draw = mode === 1 ? (...what) => delay(4, ...what) : mode === 2 || misc & LATER && mode !== -1 ? (...what) => delay(5, ...what) : put;
    const cut = y => rows === undefined ? undefined : rows - Math.max(0, y), moved = h('gfxYOffset');
    draw(g, p - 1, colours, px, py + (blend ? 0 : moved), {rows: blend ? rows : cut(moved), blend, id});
    if (blend) return;
    const size = h('graphicSize'), g2 = h('overlaySpriteID'), own = this.colourOf(h('displayColorPlayerID'));
    if (size >= 2 && size !== 4 && i('overlayImageID') > 0) draw(g2, i('overlayImageID') - 1, own, px, py + h('overlayImageYOffset'), {rows: cut(h('overlayImageYOffset')), id});
    if (size >= 3 && i('imageID2') > 0) draw(size === 4 ? g : g2, i('imageID2') - 1, own, px, py + h('imageID2YOffset_OR_trailImageID'), {rows: cut(h('imageID2YOffset_OR_trailImageID')), id});
  }

  // arrows, stones, fire, smoke, flags, braziers, heads. source: renderMap after END RENDER UNITS
  thing(nr, n, X, Y, lift, how, put, delay) {
    const v = this.things.view, at = (nr - 1) * this.things.size, E = AT.thing, h = name => v.getInt16(at + E[name], true), g = h('gm'), low = how.low || this.lowered;
    let p = v.getInt32(at + E.picture, true), up = v.getInt16(at + E.height, true), now = false;
    if (g <= 0) return;
    if (h('kind') === CROW || h('kind') === GULL || g === gm.cow && v.getInt16(at + E.hit, true) === 0 && h('kind') === 23) { if (h('picture2') > 0) p = h('picture2'); }
    if (g === gm.flags || g === gm.crusader || g === gm.heads) { if (how.flat) return; }
    if (g === gm.flags || g === gm.crusader || g === gm.info || gm.fire.includes(g)) { now = g === gm.flags || g === gm.crusader || g === gm.info; if (low || how.flat) up = lift; }
    else if (g === gm.brazier) { now = true; up = how.flat ? lift : low ? lift + (this.site[n] ? 20 : 0) : up + 4 + lift - this.height[n] - (this.site[n] ? 10 : 0); }
    else if (g === gm.heads) { now = true; const merlon = this.logic[n] & MERLON ? 18 : 0; up = low ? lift + (this.site[n] ? 20 : 0) + merlon : up + 7 + lift - this.height[n] + merlon; }
    else if (g === gm.cow && v.getInt16(at + E.hit, true) && (low || how.flat)) up = lift;
    if (!how.houses && (g === gm.flags || g === gm.crusader)) p = this.still('b', 'e' + nr, g + '.' + n, p);
    const blend = h('blend'), what = [g, p - 1, this.colourOf(v.getInt32(at + E.colour, true)), X + h('x') - h('originX'), Y + h('y') - h('originY') - up, blend < 0 ? {mask: h('picture2') - 1, blend: -1 - blend} : {blend}];
    if (now) put(...what); else delay(5, ...what);
  }

  // source: renderGmOverlayBuilding, renderBuildingStatusIconsAndCracks and renderBuildingAnimation, called in the second pass of renderMap
  onHouse(n, nr, at, misc, X, Y, flatY, how, put, files) {
    const v = this.houses.view, B = AT.building, h = name => v.getInt16(at + B[name], true), i = name => v.getInt32(at + B[name], true), kind = h('buildingType'), id = 'b' + nr, low = how.low || this.lowered;
    const colours = this.colourOf(i('renderColorPlayerID'));
    const now = (a, b) => how.houses || !a ? a : this.still('b', nr + '.' + b, kind + '.' + h('state') + '.' + i('uid'), a);
    const moves = (x, y) => { const p = now(i('animationFrame'), 'own'); if (h('renderAnimation') && p && !v.getUint8(at + B.drawBridgeState1) && !this.flattened) put(h('spriteID2'), p - 1, colours, h('spriteOffetX') + x, h('spriteOffetY') + y, {blend: h('renderBlendStrength'), id}); };
    if (kind === 49) {
      if (!low && (misc & 12) === 12) moves(X + 16, flatY + 40);
      if (low || (misc & 12) === 12 || !(misc & OVERLAY)) return;
    } else if (!(misc & OVERLAY)) {
      if (!(misc & MAIN)) return;
      const one = (n, g, dx, dy) => { const p = low || how.flat ? 0 : v.getInt32(at + slot(n), true); if (p) put(g, p - 1, this.colourOf(0), X + dx, Y + dy, {id}); };
      if (CRACKS[kind]) CRACKED.forEach((n, k) => one(n, gm.cracks, CRACKS[kind][2 * k], CRACKS[kind][2 * k + 1]));
      if (kind === 4 && i('displayOwnerFlag')) { const p = now(i('overlayImageID'), 'flag'); if (p) put(gm.small, p - 1, colours, X - 30, Y - 67, {id}); }
      if (DOORS[kind]) { if (h('renderAnimation') && i('animationFrame')) for (const door of DOORS[kind]) one(...door); } else moves(X, Y);
      return;
    }
    if (i('displayOwnerFlag') && kind !== 55 && !this.flattened) {
      const busy = h('tickRelatedVisuallyActiveIndicator'), fades = busy > 0 && busy < 5 ? (32 - Math.floor(busy * 32 / 5)) % 32 : 0;
      const goods = (n, g, dx, dy) => { const p = v.getInt32(at + slot(n), true), its = p && files.size(g, p - 1); if (its) put(g, p - 1, this.colourOf(0), X - (its.w >> 1) + 15 + dx, Y - its.h + dy, {blend: fades, id}); };
      const place = kind === 19 || kind === 11 ? Array.from({length: 16}, (_, k) => v.getInt32(at + B.tileRefs + 4 * k, true)).indexOf(n) : -1;
      if (kind === 19 && place >= 0) goods(GRANARY[place], gm.goods, 0, -5);
      else if (kind === 11 && place >= 0) {
        if (place in ARMOURY) { const p = v.getInt32(at + slot(ARMOURY[place]), true); if (p < 32) goods(ARMOURY[place], gm.shields, -10, -15 + files.origin(gm.shields)[1]); else goods(ARMOURY[place], gm.goods, 0, -15); }
        if (place === 0) { const p = now(v.getInt32(at + slot(18), true), 'flag'); if (p) put(gm.small, p - 1, colours, X - 38, Y - 136, {id}); }
      }
      else if (kind === 5) this.mine(at, X, Y, colours, now, put, id);
      else if (!(low && LOW_WITHOUT.has(kind))) for (const [n, g, dx, dy, blend] of ON_TOP[kind] || []) {
        if (low && kind === 47 && n > 10) continue;
        const p = now(v.getInt32(at + slot(n), true), n); if (!p) continue;
        const its = d => typeof d === 'function' ? d(p) : d === 'x' ? h('spriteOffetX') : d === 'y' ? h('spriteOffetY') : d, more = {id, blend: blend === 'busy' ? fades : blend === 'blend' ? h('renderBlendStrength') : blend || (g === 98 && h('renderBlendStrength')) || 0};
        if (g === 'own') { const file = this.gmOf[p]; if (file) put(file, p - this.first[file], this.colourOf(0), X + dx, Y + dy, more); }
        else put(g, p - 1, n === 0 ? colours : this.colourOf([18, 13].includes(kind) && n === 1 ? 2 : kind === 20 ? 1 : 0), X + its(dx), Y + its(dy), more);
        if (kind === 35 && n === 1 && p < 38) put(98, 37, this.colourOf(0), X - 2, Y - 73, more);
      }
    }
  }
  mine(at, X, Y, colours, now, put, id) {
    const v = this.houses.view, B = AT.building, step = v.getInt16(at + B.extraAnimationState1, true), does = v.getInt16(at + B.state, true), own = this.colourOf(0);
    const one = (n, g, x, y, c, blend) => { const p = now(v.getInt32(at + slot(n), true), n); if (p) put(g, p - 1, c, X + x, Y + y, {id, blend}); };
    one(0, gm.small, -39, -33, colours);
    one(2, 47, step === 0 ? -31 : -26, step === 0 ? -88 : -157, own, step ? v.getUint8(at + B.smelterBlendStrength) : 0);
    one(4, 47, -31, -89, own); one(11, 47, -23, -54, own);
    one(1, 47, does < 6 ? -35 : -51, [-70, -56, -70, -78, -89, -89][does] ?? -70, own);
    one(3, 47, -51, -84, own);
  }
}

// ---- the game's files of pictures. source of the format: VillageStudio/lib/gm1.js, measured there on the files
const HEAD = 88, PALETTE = 512, ROW = [2, 6, 10, 14, 18, 22, 26, 30, 30, 26, 22, 18, 14, 10, 6, 2];
const opaque = c => c << 1 & 0xfffe | 1;  // 0RRRRRGGGGGBBBBB -> RRRRRGGGGGBBBBB1
class Files {
  // `index`: [name, kind, how many, x and y of the origin] for each file; fetched(name) gives a promise of its bytes, ready() is told
  constructor(index, fetched, ready) { this.index = [null, ...index]; this.fetched = fetched; this.ready = ready; this.open = new Map(); this.done = new Map(); this.failed = new Set(); }
  file(g) {
    if (this.open.has(g)) return this.open.get(g);
    this.open.set(g, null);
    const its = this.index[g];
    if (its && its[2]) this.fetched(its[0]).then(bytes => { this.add(g, bytes); this.ready(); }, () => this.failed.add(its[0]));
    return null;
  }
  add(g, bytes) { const view = new DataView(bytes), many = view.getUint32(12, true), heads = HEAD + 10 * PALETTE; this.open.set(g, {view, many, kind: view.getUint32(20, true), at: heads, heads: heads + 8 * many, data: heads + 24 * many}); }
  get waiting() { return [...this.open].some(([g, file]) => !file && this.index[g] && this.index[g][2] && !this.failed.has(this.index[g][0])); }
  origin(g) { const its = this.index[g]; return its ? [its[3], its[4]] : [0, 0]; }
  size(g, p) { const file = this.file(g); if (!file || p < 0 || p >= file.many) return null; const at = file.heads + 16 * p; return {w: file.view.getUint16(at, true), h: file.view.getUint16(at + 2, true)}; }
  // one picture: {w, h, dx, dy, pixels}, null where there is none, undefined while its file is on the way. part: 'tile' the ground of a
  // tile, 'top' what rises above it, 'side' its side, else the whole picture
  picture(g, p, colours, part) {
    const file = this.file(g); if (!file) return undefined;
    const own = file.kind === 2 ? Math.max(0, Math.min(9, colours)) : 0, key = ((g * 65536 + p) * 10 + own) * 4 + (part === 'top' ? 1 : part === 'side' ? 2 : part === 'tile' ? 3 : 0);
    let its = this.done.get(key);
    if (its === undefined) { its = this.make(file, p, own, part); if (its) its.key = key; this.done.set(key, its); }
    return its;
  }
  make(file, p, own, part) {
    const {view} = file; if (p < 0 || p >= file.many || (part === 'top' || part === 'tile') && file.kind !== 3 || part === 'side' && file.kind !== 5) return null;
    const head = file.heads + 16 * p, w = view.getUint16(head, true), h = view.getUint16(head + 2, true), from = file.data + view.getUint32(file.at + 4 * p, true), end = from + view.getUint32(file.at + 4 * (file.many + p), true);
    if (part === 'tile') { const pixels = new Uint16Array(480); let at = from; for (let y = 0; y < 16; y++) for (let x = 15 - ROW[y] / 2, n = ROW[y]; n; n--, x++, at += 2) pixels[y * 30 + x] = opaque(view.getUint16(at, true)); return {w: 30, h: 16, dx: 0, dy: 0, pixels}; }
    if (part === 'top') {
      const up = view.getUint16(head + 10, true), wide = view.getUint8(head + 14);
      return view.getUint8(head + 12) && wide ? {w: wide, h: up + 7, dx: view.getInt8(head + 13), dy: -up, pixels: this.unpack(view, from + 512, end, wide, up + 7, null)} : null;
    }
    if (!w || !h) return null;
    if (file.kind === 5 || file.kind === 7) { const rows = Math.max(0, part === 'side' ? h - 7 : h), pixels = new Uint16Array(w * rows); for (let i = 0; i < w * rows && from + 2 * i + 1 < end; i++) pixels[i] = opaque(view.getUint16(from + 2 * i, true)); return rows ? {w, h: rows, dx: 0, dy: 0, pixels} : null; }
    return {w, h, dx: 0, dy: 0, pixels: this.unpack(view, from, end, w, h, file.kind === 2 ? HEAD + PALETTE * own : null)};
  }
  unpack(view, at, end, w, h, palette) {
    const pixels = new Uint16Array(w * h), colour = () => { let c; if (palette === null) { c = view.getUint16(at, true); at += 2; } else c = view.getUint16(palette + 2 * view.getUint8(at++), true); return opaque(c); };
    let x = 0, y = 0;
    while (at < end && y < h) {
      const token = view.getUint8(at++), kind = token & 0xe0; let many = (token & 31) + 1;
      if (kind === 0x80) { y++; x = 0; } else if (kind === 0x20) x += many;
      else if (kind === 0x40) { const c = colour(); for (; many; many--, x++) if (x < w) pixels[y * w + x] = c; }
      else if (kind === 0) for (; many && at < end; many--, x++) { const c = colour(); if (x < w) pixels[y * w + x] = c; }
      else break;
    }
    return pixels;
  }
}

// ---- the canvas: all pictures of one frame in one go, in the order they come
const SHEET = 2048, SHEETS = 8, FLOATS = 16;  // source: made up - eight sheets of four million pixels hold all of a big castle; when they are full they are filled anew
const VERTEX = `#version 300 es
in vec2 corner; in vec4 place; in vec4 from; in vec4 more; in vec4 mask; uniform vec4 view; flat out vec2 begin; flat out vec4 its; flat out vec4 how; flat out vec4 cover; flat out vec2 size;
void main() { begin = place.xy; its = from; how = more; cover = mask; size = place.zw; vec2 p = (place.xy - 1.0 + corner * (place.zw + 2.0) - view.xy) * view.zw; gl_Position = vec4(p.x - 1.0, 1.0 - p.y, 0.0, 1.0); }`;
const PIXEL = `#version 300 es
precision highp float; precision highp int; precision highp sampler2DArray;
flat in vec2 begin; flat in vec4 its; flat in vec4 how; flat in vec4 cover; flat in vec2 size; uniform sampler2DArray sheets; uniform vec4 ends; out vec4 colour;
void main() {
  // the same dot of the game for every picture that covers it, so that no gap opens between two tiles
  ivec2 p = ivec2(floor(vec2(ends.x + gl_FragCoord.x / ends.z, ends.y - gl_FragCoord.y / ends.z)) - begin);
  if (p.x < 0 || p.y < 0 || p.x >= int(size.x) || p.y >= int(size.y)) discard;
  if (how.y > 0.5) {
    int half_ = int(how.y) - 1; if (half_ == 1 && p.x < 14 || half_ == 2 && p.x > 15 || half_ == 3 && (p.x < 14 || p.x > 15)) discard;
    int lean = min(p.x >> 1, (29 - p.x) >> 1); p.y -= lean; if (p.y < 0 || p.y >= int(how.z)) discard; p.y = (p.y + int(cover.w)) % int(how.w);
  }
  vec4 c = texelFetch(sheets, ivec3(ivec2(its.xy) + p, int(its.z)), 0);
  float solid = 1.0 - how.x / 32.0;
  if (cover.z >= 0.0) solid = clamp((texelFetch(sheets, ivec3(ivec2(cover.xy) + p, int(cover.z)), 0).b * 31.0 - cover.w) / 31.0, 0.0, 1.0);
  if (c.a < 0.5 || solid <= 0.0) discard;
  colour = vec4(c.rgb * solid, solid);
}`;
class Screen {
  constructor(canvas, files) {
    this.canvas = canvas; this.files = files; const gl = this.gl = canvas.getContext('webgl2', {alpha: false, antialias: false});
    if (!gl) throw new Error('WebGL 2 fehlt');
    const program = gl.createProgram();
    for (const [kind, text] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, PIXEL]]) { const shader = gl.createShader(kind); gl.shaderSource(shader, text); gl.compileShader(shader); if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader)); gl.attachShader(program, shader); }
    gl.linkProgram(program); if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
    gl.useProgram(program); this.view = gl.getUniformLocation(program, 'view'); this.ends = gl.getUniformLocation(program, 'ends'); this.big = null;
    gl.bindTexture(gl.TEXTURE_2D_ARRAY, gl.createTexture()); gl.texStorage3D(gl.TEXTURE_2D_ARRAY, 1, gl.RGB5_A1, SHEET, SHEET, SHEETS);
    for (const side of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D_ARRAY, side, gl.NEAREST);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 2);
    const corner = gl.getAttribLocation(program, 'corner'); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW); gl.enableVertexAttribArray(corner); gl.vertexAttribPointer(corner, 2, gl.FLOAT, false, 0, 0);
    this.buffer = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, this.buffer);
    ['place', 'from', 'more', 'mask'].forEach((name, n) => { const a = gl.getAttribLocation(program, name); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 4, gl.FLOAT, false, FLOATS * 4, n * 16); gl.vertexAttribDivisor(a, 1); });
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    this.list = new Float32Array(FLOATS * 4096); this.empty();
  }
  target(width, height, own) {
    const gl = this.gl; if (!own) { gl.bindFramebuffer(gl.FRAMEBUFFER, null); return; }
    if (!this.big || this.big.width !== width || this.big.height !== height) {
      if (this.big) { gl.deleteFramebuffer(this.big.frame); gl.deleteRenderbuffer(this.big.store); }
      this.big = {width, height, frame: gl.createFramebuffer(), store: gl.createRenderbuffer()};
      gl.bindRenderbuffer(gl.RENDERBUFFER, this.big.store); gl.renderbufferStorage(gl.RENDERBUFFER, gl.RGBA8, width, height);
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.big.frame); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, this.big.store);
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.big.frame);
  }
  empty() { this.where = new Map(); this.shelves = []; this.sheet = 0; this.low = 0; }
  // a place on a sheet for a picture: on the first shelf that is high enough and not much higher
  put(its) {
    const known = this.where.get(its.key); if (known) return known;
    const tall = Math.ceil(its.h / 8) * 8; if (its.w > SHEET || its.h > SHEET) return null;
    let shelf = this.shelves.find(s => s.h >= tall && s.h <= tall + 8 && s.x + its.w <= SHEET);
    if (!shelf) {
      if (this.low + tall > SHEET) { this.sheet++; this.low = 0; }
      if (this.sheet >= SHEETS) { this.full = true; return null; }
      shelf = {x: 0, y: this.low, h: tall, sheet: this.sheet}; this.low += tall; this.shelves.push(shelf); if (this.shelves.length > 64) this.shelves.shift();
    }
    const at = [shelf.x, shelf.y, shelf.sheet], gl = this.gl; shelf.x += its.w;
    gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, at[0], at[1], at[2], its.w, its.h, 1, gl.RGBA, gl.UNSIGNED_SHORT_5_5_5_1, its.pixels);
    this.where.set(its.key, at); return at;
  }
  // `middle`: the tile in the middle, `scale`: how many dots of the canvas one pixel of the game takes
  draw(sight, how, middle, scale, now) {
    const gl = this.gl, {width, height} = this.canvas, left = Math.round((middle[0] - middle[1]) * 16 * scale - width / 2) / scale, top = Math.round((middle[0] + middle[1]) * 8 * scale - height / 2) / scale, box = [left, top, left + width / scale, top + height / scale];
    for (let again = 0; again < 2; again++) {
      let many = 0; this.full = false; this.hits = [];
      sight.paint({...how, box}, now, this.files, (g, p, colours, x, y, more) => {
        const its = this.files.picture(g, p, colours, more.part); if (!its) return;
        const side = more.part === 'side', rows = side ? more.rows + 7 : more.rows === undefined ? its.h : Math.min(its.h, more.rows); x += its.dx; y += its.dy;
        if (rows <= 0 || more.blend >= 32 || x > box[2] || y > box[3] || x + its.w < box[0] || y + rows < box[1]) return;
        const at = this.put(its); if (!at) return;
        let cover = null; if (more.mask !== undefined) { const mask = this.files.picture(g, more.mask, colours); cover = mask && this.put(mask); if (!cover) return; }
        if ((many + 1) * FLOATS > this.list.length) { const list = new Float32Array(this.list.length * 2); list.set(this.list); this.list = list; }
        const l = this.list; let i = many++ * FLOATS;
        l[i++] = x; l[i++] = y; l[i++] = its.w; l[i++] = rows; l[i++] = at[0]; l[i++] = at[1]; l[i++] = at[2]; l[i++] = 0;
        l[i++] = cover ? 0 : more.blend || 0; l[i++] = side ? 1 + more.half : 0; l[i++] = side ? more.rows : 0; l[i++] = its.h; l[i++] = cover ? cover[0] : 0; l[i++] = cover ? cover[1] : 0; l[i++] = cover ? cover[2] : -1; l[i++] = cover ? more.blend : side ? more.from : 0;
        if (more.id && !side) this.hits.push(more.id, its, x, y, rows);
      });
      if (this.full && !again) { this.empty(); continue; }
      const finer = scale < 0.9 && Math.max(width, height) * 2 <= gl.getParameter(gl.MAX_TEXTURE_SIZE) ? 2 : 1;  // from far away four dots are made into one
      this.target(finer * width, finer * height, finer > 1);
      gl.viewport(0, 0, finer * width, finer * height); gl.clearColor(0.07, 0.08, 0.1, 1); gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniform4f(this.view, left, top, 2 * scale / width, 2 * scale / height); gl.uniform4f(this.ends, left, top + height / scale, scale * finer, 0);
      gl.bufferData(gl.ARRAY_BUFFER, this.list.subarray(0, many * FLOATS), gl.DYNAMIC_DRAW); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, many);
      if (finer > 1) { gl.bindFramebuffer(gl.READ_FRAMEBUFFER, this.big.frame); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, null); gl.blitFramebuffer(0, 0, 2 * width, 2 * height, 0, 0, width, height, gl.COLOR_BUFFER_BIT, gl.LINEAR); }
      this.many = many; this.left = left; this.top = top; this.scale = scale; return;
    }
  }
  // who is drawn at a dot of the canvas: 'u12' a person, 'b7' a building, 't3' a tree, or null
  at(x, y, wanted = () => true) {
    const px = Math.floor(x / this.scale + this.left), py = Math.floor(y / this.scale + this.top), hits = this.hits || [];
    for (let i = hits.length - 5; i >= 0; i -= 5) {
      const its = hits[i + 1], a = px - Math.floor(hits[i + 2]), b = py - Math.floor(hits[i + 3]);
      if (a >= 0 && b >= 0 && a < its.w && b < hits[i + 4] && its.pixels[b * its.w + a] & 1 && wanted(hits[i])) return hits[i];
    }
    return null;
  }
}
if (typeof module !== 'undefined') module.exports = {Sight, Files, AT, ON_TOP, WATER};
