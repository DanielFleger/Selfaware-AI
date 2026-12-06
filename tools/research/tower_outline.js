// Outline strips of the siege tower (Daniel 06.12.2026 23:54 "Ja, Umrisse bauen"). The AI-Toolkit GM1 reader decodes the shapes
// of gm/body_siege_tower.gm1 right, only the colours come out as noise (checker 06.12.2026) - so this keeps the shape (alpha) and
// paints it grey: inside light grey, edge dark grey. Colours: unknown, said on the page. (try 2; try 1, tower_outline.py, read the
// tokens wrongly and drew line diamonds)
// Call: node tower_outline.js <AI-Toolkit dir> <game dir> <out dir>
const fs = require('fs');
const path = require('path');
const [toolkit, game, outDir] = process.argv.slice(2);
const { readGm1, tgxToRgba } = require(path.resolve(toolkit, 'src', 'node', 'gm1.js'));
const { encodeRgbaPng } = require(path.resolve(toolkit, 'src', 'node', 'pixel-image.js'));
const g = readGm1(fs.readFileSync(path.join(game, 'gm', 'body_siege_tower.gm1')));
// pictures the code sets (UpdateSiegeTower @ 00544750): standing facing + 1 and (facing + 4) mod 8 + 0x49 (lines 56-91), moving
// facing + 9 + (field231 / 2) * 8 (lines 325-366, updateUnits 698-713), docked facing / 2 + 0x51 (lines 609-647), destroyed 0x55
const range = (n) => [...Array(n).keys()];
const SETS = {
  stand: range(8).map((f) => [f]),
  stand_front: range(8).map((f) => [((f + 4) % 8) + 0x48]),
  move: range(8).map((f) => range(8).map((k) => f + 8 + k * 8)),
  docked: [0, 2, 4, 6].map((f) => [f / 2 + 0x50]),
  destroyed: [[0x54]],
};
function shape(n) {
  const p = g.pictures[n];
  const raw = g.buffer.subarray(g.picturesAt + p.offset, g.picturesAt + p.offset + p.size);
  const rgba = tgxToRgba(raw, p.width, p.height, g.palettes[0]);
  return { w: p.width, h: p.height, a: (x, y) => x >= 0 && y >= 0 && x < p.width && y < p.height && rgba[(y * p.width + x) * 4 + 3] > 0 };
}
fs.mkdirSync(outDir, { recursive: true });
const cw = Math.max(...g.pictures.map((p) => p.width));
const ch = Math.max(...g.pictures.map((p) => p.height));
for (const [name, grid] of Object.entries(SETS)) {
  const cols = Math.max(...grid.map((r) => r.length));
  const W = cw * cols;
  const H = ch * grid.length;
  const out = Buffer.alloc(W * H * 4);
  grid.forEach((line, gy) => line.forEach((idx, gx) => {
    const s = shape(idx);
    for (let y = 0; y < s.h; y++) {
      for (let x = 0; x < s.w; x++) {
        if (!s.a(x, y)) continue;
        const edge = !s.a(x + 1, y) || !s.a(x - 1, y) || !s.a(x, y + 1) || !s.a(x, y - 1);
        const v = edge ? 60 : 200;
        const o = ((gy * ch + y) * W + gx * cw + x) * 4;
        out[o] = v; out[o + 1] = v; out[o + 2] = v; out[o + 3] = 255;
      }
    }
  }));
  const file = path.join(outDir, 'outline_' + name + '.png');
  fs.writeFileSync(file, encodeRgbaPng(W, H, out));
  console.log(file, cols + ' x ' + grid.length + ' cells of ' + cw + ' x ' + ch);
}
