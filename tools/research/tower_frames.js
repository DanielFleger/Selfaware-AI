// Picture strips of the siege tower in the game's colours (Daniel 06.12.2026 23:54 "Ja, Umrisse bauen", 07.12.2026 "Ja, Farben
// suchen"). Until 07.12.2026 this was tower_outline.js and painted only grey shapes, because the colours were wrongly taken as
// unknown. Where the colours come from (read 07.12.2026):
//   spawnUnit @ 0053e440 lines 48-51 and UpdateSiegeTower @ 00544750 lines 50-51 (every tick) set calculatedOwnerPlayerIndex and
//   displayColorPlayerID to 0; renderMap @ 004e8cf0 line 910 passes the first on as the colour owner of the first layer (line 913:
//   9 only if field43_0x5a is set - its only writer, setMoveDelayForUnitsOnSameTiles @ 0052f260 line 25, sets 0), lines 1034 and
//   1434 the second for the other layers; renderUnitAnimationUnk @ 0044fbf0 lines 24-34 takes palette SEC_PlayerSlotUnitColor[owner]
//   of the unit's own picture file; SEC_PlayerSlotUnitColor is reset from DAT_DefaultPlayerSlotUnitColor (0x00ab7e30 in
//   Stronghold Crusader.exe: 0,1,3,4,2,6,5,7,8), so owner 0 is palette 0. Palettes 1-8 of body_siege_tower.gm1 are the general
//   default palette (75 of 199 gm files hold it, e.g. palette 0 of body_catapult.gm1) and give noise.
// Call: node tower_frames.js <AI-Toolkit dir> <game dir> <out dir>
const fs = require('fs');
const path = require('path');
const [toolkit, game, outDir] = process.argv.slice(2);
const { readGm1, tgxToRgba } = require(path.resolve(toolkit, 'src', 'node', 'gm1.js'));
const { encodeRgbaPng } = require(path.resolve(toolkit, 'src', 'node', 'pixel-image.js'));
const g = readGm1(fs.readFileSync(path.join(game, 'gm', 'body_siege_tower.gm1')));
const TOWER_PALETTE = 0; // source: DAT_DefaultPlayerSlotUnitColor[0] = 0 for owner 0 (UpdateSiegeTower lines 50-51), see above
// pictures the code sets (UpdateSiegeTower @ 00544750), 0-based here (the game counts from 1): standing facing + 1 and
// (facing + 4) mod 8 + 0x49 (lines 56-91), moving facing + 9 + (field231 / 2) * 8 (lines 325-366, updateUnits 698-713), docked
// facing / 2 + 0x51 (lines 609-647), destroyed 0x55 (lines 649-655)
const range = (n) => [...Array(n).keys()];
const SETS = {
  stand: range(8).map((f) => [f]),
  stand_front: range(8).map((f) => [((f + 4) % 8) + 0x48]),
  move: range(8).map((f) => range(8).map((k) => f + 8 + k * 8)),
  docked: [0, 2, 4, 6].map((f) => [f / 2 + 0x50]),
  destroyed: [[0x54]],
};
function picture(n) {
  const p = g.pictures[n];
  const raw = g.buffer.subarray(g.picturesAt + p.offset, g.picturesAt + p.offset + p.size);
  return { w: p.width, h: p.height, rgba: tgxToRgba(raw, p.width, p.height, g.palettes[TOWER_PALETTE]) };
}
// The tower as the game draws it (Daniel 07.12.2026 18:45 "Ja, Turm-Bewegung"): renderMap @ 004e8cf0 lines 1015-1060 draws
// gfxNumber, then imageIDUnk, then imageID2, each at drawY + its own offset (field62_0x86, field63_0x88, drawYOffset) and with
// the height cut by a positive offset (the bottom rows stay away). Layers per state, 1-based picture numbers as in the code:
// UpdateSiegeTower @ 00544750 standing lines 56-91, moving 325-353 (+ updateUnits @ 00579300 lines 698-713 / 754-761 step the
// wheel layer by (field231 / 2) * 8), docked 615-637 (destroyed is one picture, set 'destroyed').
const BACK = (f) => f === 0 || f === 6 || f === 7; // source: UpdateSiegeTower lines 59-60, 327, 615 (facings 0, 6, 7)
const WHEELS_DOWN = 0x47; // source: UpdateSiegeTower lines 74, 83, 339, 346 (field63_0x88 / drawYOffset)
const RAMP_UP = -0x33; // source: UpdateSiegeTower lines 619, 637 (field62_0x86 / drawYOffset of the docked ramp)
const ramp = (f) => ((f + 4) % 8) + 0x49;
const layersStand = (f, k) => (BACK(f) ? [[ramp(f), 0], [f + 1, 0], [f + 9 + k * 8, WHEELS_DOWN]]
  : [[f + 1, 0], [f + 9 + k * 8, WHEELS_DOWN], [ramp(f), 0]]);
const layersDocked = (f) => (BACK(f) ? [[(f >> 1) + 0x51, RAMP_UP], [f + 1, 0], [f + 9, WHEELS_DOWN]]
  : [[f + 1, 0], [f + 9, WHEELS_DOWN], [(f >> 1) + 0x51, RAMP_UP]]);
const COMPOSED = {
  game_stand: range(8).map((f) => [layersStand(f, 0)]),
  game_move: range(8).map((f) => range(8).map((k) => layersStand(f, k))),
  // docking (Daniel 07.12.2026 18:52 "Ja, so machen"): row 1 before (US_STAND_UPUnk, raised ramp, UpdateSiegeTower lines
  // 441-475), row 2 docked (lines 609-637); the game switches in one step at line 486, the file has no pictures in between
  game_dock: [range(8).map((f) => layersStand(f, 0)), range(8).map((f) => layersDocked(f))],
};
function compose(layers) {
  const up = -RAMP_UP; // room above for the raised layer
  const w = 250, h = 250 + up; // source: every picture of body_siege_tower.gm1 is 250 x 250 (tower_palette_probe.js, 07.12.2026)
  const rgba = Buffer.alloc(w * h * 4);
  for (const [n1, off] of layers) {
    const s = picture(n1 - 1);
    const rows = s.h - Math.max(off, 0);
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < s.w; x++) {
        const i = (y * s.w + x) * 4;
        if (!s.rgba[i + 3]) continue;
        const o = ((y + up + off) * w + x) * 4;
        rgba[o] = s.rgba[i]; rgba[o + 1] = s.rgba[i + 1]; rgba[o + 2] = s.rgba[i + 2]; rgba[o + 3] = 255;
      }
    }
  }
  return { w, h, rgba };
}
Object.assign(SETS, COMPOSED);
fs.mkdirSync(outDir, { recursive: true });
// Every picture is a 250 x 250 cell with the drawing somewhere inside. Each set is cut to the box all its pictures fill together
// (so the pictures keep their places against each other), and a set with one picture per facing lies in one row, facings side
// by side - 07.12.2026: uncut and stacked, the page shrank each tower to about 50 pixels.
for (const [name, set] of Object.entries(SETS)) {
  const grid = set.every((r) => r.length === 1) ? [set.map((r) => r[0])] : set;
  const pics = grid.map((line) => line.map((c) => (Array.isArray(c) ? compose(c) : picture(c))));
  let x0 = Infinity, y0 = Infinity, x1 = -1, y1 = -1;
  for (const s of pics.flat()) {
    for (let y = 0; y < s.h; y++) {
      for (let x = 0; x < s.w; x++) {
        if (!s.rgba[(y * s.w + x) * 4 + 3]) continue;
        x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y);
      }
    }
  }
  const cw = x1 - x0 + 1;
  const ch = y1 - y0 + 1;
  const cols = Math.max(...grid.map((r) => r.length));
  const W = cw * cols;
  const H = ch * grid.length;
  const out = Buffer.alloc(W * H * 4); // transparent where the picture has no pixel
  pics.forEach((line, gy) => line.forEach((s, gx) => {
    for (let y = y0; y <= y1; y++) {
      for (let x = x0; x <= x1; x++) {
        const i = (y * s.w + x) * 4;
        if (!s.rgba[i + 3]) continue;
        const o = ((gy * ch + y - y0) * W + gx * cw + x - x0) * 4;
        out[o] = s.rgba[i]; out[o + 1] = s.rgba[i + 1]; out[o + 2] = s.rgba[i + 2]; out[o + 3] = 255;
      }
    }
  }));
  const file = path.join(outDir, 'tower_' + name + '.png');
  fs.writeFileSync(file, encodeRgbaPng(W, H, out));
  console.log(file, cols + ' x ' + grid.length + ' cells of ' + cw + ' x ' + ch, 'palette', TOWER_PALETTE);
}
