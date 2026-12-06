// Rubble ground tiles of a destroyed building as one PNG sheet (Daniel 06.12.2026 16:25: "ich habe zumindest im spiel noch nie
// schutt gesehen"). The game draws them in updateGfxLayer @ 00509180 (export lines 104-149): ground picture group 0x95 =
// gm/tile_ruins.gm1 (gm name table record 149), picture = 0 or 12 (by the type of the building that stood there) + 4 for an inner
// tile, + 0 for an edge tile (MiscDisplayLayer 0x2000), + random 0-7.
// Call: node tools/research/rubble_tiles.js <VillageStudio/lib> <game dir> <out.png>
const fs = require('fs');
const path = require('path');
const [vsLib, game, out] = process.argv.slice(2);
const { leseGm1, bildVon, pngRgba } = require(path.resolve(vsLib, 'gm1.js'));

const g = leseGm1(fs.readFileSync(path.join(game, 'gm', 'tile_ruins.gm1')));
const n = g.bilder.length;
const pics = Array.from({ length: n }, (_, i) => bildVon(g, i));
const cw = Math.max(...pics.map((p) => p.breite));
const ch = Math.max(...pics.map((p) => p.hoehe));
const cols = 12; // source: picture numbers above: one row per group of 12 (0-11 and 12-23)
const rows = Math.ceil(n / cols);
const W = cols * cw;
const H = rows * ch;
const rgba = Buffer.alloc(W * H * 4, 0);
pics.forEach((p, i) => {
  const ox = (i % cols) * cw;
  const oy = Math.floor(i / cols) * ch;
  for (let y = 0; y < p.hoehe; y++) {
    for (let x = 0; x < p.breite; x++) {
      const s = (y * p.breite + x) * 4;
      const d = ((oy + y) * W + ox + x) * 4;
      p.rgba.copy(rgba, d, s, s + 4);
    }
  }
});
fs.writeFileSync(out, pngRgba(W, H, rgba));
console.log(JSON.stringify({ out, pictures: n, cell_w: cw, cell_h: ch, cols }));
