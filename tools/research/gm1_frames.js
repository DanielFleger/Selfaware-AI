// Exports pictures of a unit .gm1 as one PNG strip (worker wiki, Daniel 01.12.2026 19:57 "pro state direkt die animationsframe/die animation
// absielne und zeigen wo diese im spiel gespeichert ist"). Uses the AI-Toolkit GM1 reader and PNG writer - no second way.
// Call: node gm1_frames.js <AI-Toolkit dir> <file.gm1> <out.png> <pictures> [palette]
//   pictures = 0-based picture indices, comma list ("760,768,776") or range "first:step:count" ("768:8:12"); several rows
//   separated by "/" (one row per facing: "768:8:12/769:8:12/...").
//   The sheet has one cell per picture, no gap, every cell the size of the largest picture (body_*.gm1: all 100x100), picture
//   bottom-left in its cell - so cell (row r, column i) starts at x = i * cell width, y = r * cell height (the wiki page steps
//   through it with that). Prints one JSON line: {out, cell_w, cell_h, rows, count_in_file}.
const fs = require('fs');
const path = require('path');
// optional: <top file.gm1> <top pictures> [<file.gm1> <pictures> ...] - more layers drawn over every cell in that order, bottom-left
// like the first (the knight's rider: renderUnits @ 004e7810 lines 215-234 draws imageIDUnk from gmIDUnk over the body; the siege
// engines' third layer imageID2 from the same file, lines 237-253; stage H 06.12.2026)
const [toolkit, gm1File, out, spec, pal, ...layerArgs] = process.argv.slice(2);
const { readGm1, tgxToRgba } = require(path.resolve(toolkit, 'src', 'node', 'gm1.js'));
const { encodeRgbaPng } = require(path.resolve(toolkit, 'src', 'node', 'pixel-image.js'));

function pictureList(s) {
  if (s.includes(':')) {
    const [first, step, count] = s.split(':').map(Number);
    return Array.from({ length: count }, (_, i) => first + i * step);
  }
  return s.split(',').map(Number);
}

const g = readGm1(fs.readFileSync(gm1File));
const DATA_TYPE = g.buffer.readUInt32LE(20); // gm1 header: 1 interface, 2 animation, 3 tiles, 4 font, 6 const-size
if (DATA_TYPE === 3) {
  console.error('tile files (type 3) are built from diamond tiles - use VillageStudio/lib/gm1.js ganzesGebaeude');
  process.exit(2);
}
const rows = spec.split('/').map(pictureList);
const wanted = rows.flat();
const bad = wanted.filter((n) => !(n >= 0 && n < g.count));
if (bad.length) {
  // a wrong index is a wrong reading of the code - stop loudly instead of leaving a gap
  console.error('picture index outside the file (0..' + (g.count - 1) + '):', bad.join(','));
  process.exit(2);
}
const picks = wanted.map((n) => {
  const p = g.pictures[n];
  const raw = g.buffer.subarray(g.picturesAt + p.offset, g.picturesAt + p.offset + p.size);
  // only animation files (header type 2) store palette numbers; interface/font/const-size files (1, 4, 6) store 16-bit colours
  const palette = DATA_TYPE === 2 ? g.palettes[pal !== undefined ? Number(pal) : p.palette] || g.palettes[0] : undefined;
  return { n, w: p.width, h: p.height, rgba: tgxToRgba(raw, p.width, p.height, palette) };
});
const extra = [];
for (let a = 0; a + 1 < layerArgs.length; a += 2) {
  const [topFile, topSpec] = [layerArgs[a], layerArgs[a + 1]];
  const tg = readGm1(fs.readFileSync(topFile));
  const tType = tg.buffer.readUInt32LE(20);
  const tWanted = topSpec.split('/').map(pictureList).flat();
  const tBad = tWanted.filter((n) => !(n >= 0 && n < tg.count));
  if (tBad.length || tWanted.length !== wanted.length) {
    console.error('layer ' + (a / 2 + 2) + ': picture index outside the file or count differs:', tBad.join(','), tWanted.length,
      wanted.length);
    process.exit(2);
  }
  extra.push(tWanted.map((n) => {
    const p = tg.pictures[n];
    const raw = tg.buffer.subarray(tg.picturesAt + p.offset, tg.picturesAt + p.offset + p.size);
    const palette = tType === 2 ? tg.palettes[pal !== undefined ? Number(pal) : p.palette] || tg.palettes[0] : undefined;
    return { n, w: p.width, h: p.height, rgba: tgxToRgba(raw, p.width, p.height, palette) };
  }));
}
const all = picks.concat(...extra);
const CW = Math.max(...all.map((p) => p.w)), CH = Math.max(...all.map((p) => p.h));
const cols = Math.max(...rows.map((r) => r.length));
const W = CW * cols, H = CH * rows.length;
const sheet = Buffer.alloc(W * H * 4);
let k = 0;
rows.forEach((row, r) => {
  row.forEach((_, i) => {
    const layers = [picks[k]].concat(extra.map((l) => l[k]));
    k += 1;
    for (const p of layers) {
      for (let y = 0; y < p.h; y += 1) {
        for (let x = 0; x < p.w; x += 1) {
          const s = (y * p.w + x) * 4, d = ((r * CH + y + CH - p.h) * W + i * CW + x) * 4;
          // the top layer covers only where it has pixels (alpha > 0)
          if (p.rgba[s + 3] === 0 && p !== layers[0]) continue;
          for (let c = 0; c < 4; c += 1) sheet[d + c] = p.rgba[s + c];
        }
      }
    }
  });
});
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, encodeRgbaPng(W, H, sheet));
console.log(JSON.stringify({ out, cell_w: CW, cell_h: CH, rows, count_in_file: g.count, data_type: DATA_TYPE }));
