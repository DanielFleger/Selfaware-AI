// Picture strips of the siege tower in the game's colours (Daniel 06.12.2026 23:54 "Ja, Umrisse bauen", 07.12.2026 "Ja, Farben
// suchen"). Until 07.12.2026 this was tower_outline.js and painted only grey shapes, because the colours were wrongly taken as
// unknown. Where the colours come from (read 07.12.2026):
//   UpdateSiegeTower @ 00544750 lines 50-51 sets calculatedOwnerPlayerIndex and displayColorPlayerID to 0 on every tick;
//   renderMap @ 004e8cf0 line 910 passes calculatedOwnerPlayerIndex on as the colour owner (line 913: 9 only if field43_0x5a is
//   set - its only writer, setMoveDelayForUnitsOnSameTiles @ 0052f260 line 25, sets 0);
//   renderUnitAnimationUnk @ 0044fbf0 lines 30-34 takes palette SEC_PlayerSlotUnitColor[owner] of the unit's own picture file;
//   SEC_PlayerSlotUnitColor is reset from DAT_DefaultPlayerSlotUnitColor (0x00ab7e30 in Stronghold Crusader.exe: 0,1,3,4,2,6,5,7,8),
//   so slot 0 is palette 0. Palettes 1-8 of body_siege_tower.gm1 are a copy of palette 0 of body_catapult.gm1 and give noise.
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
fs.mkdirSync(outDir, { recursive: true });
const cw = Math.max(...g.pictures.map((p) => p.width));
const ch = Math.max(...g.pictures.map((p) => p.height));
for (const [name, grid] of Object.entries(SETS)) {
  const cols = Math.max(...grid.map((r) => r.length));
  const W = cw * cols;
  const H = ch * grid.length;
  const out = Buffer.alloc(W * H * 4); // transparent where the picture has no pixel
  grid.forEach((line, gy) => line.forEach((idx, gx) => {
    const s = picture(idx);
    for (let y = 0; y < s.h; y++) {
      for (let x = 0; x < s.w; x++) {
        const i = (y * s.w + x) * 4;
        if (!s.rgba[i + 3]) continue;
        const o = ((gy * ch + y) * W + gx * cw + x) * 4;
        out[o] = s.rgba[i]; out[o + 1] = s.rgba[i + 1]; out[o + 2] = s.rgba[i + 2]; out[o + 3] = 255;
      }
    }
  }));
  const file = path.join(outDir, 'tower_' + name + '.png');
  fs.writeFileSync(file, encodeRgbaPng(W, H, out));
  console.log(file, cols + ' x ' + grid.length + ' cells of ' + cw + ' x ' + ch, 'palette', TOWER_PALETTE);
}
