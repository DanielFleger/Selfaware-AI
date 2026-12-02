// Writes every animation of the SHC wiki as single frames (PNG), one folder per direction, in play order - the material for the
// exports "PNG sequence" and "video" (Daniel 01.12.2026 22:03: "animationen ... im detail anschauen ... exportieren als video oder als
// png sequence"). Reads the same data as the page player (frames_by_state.json: gm1, facing_rows, sequences) and decodes the
// pictures with the AI-Toolkit GM1 reader - no second way. Every frame gets the size of the largest picture of its animation,
// picture bottom-left like in the strips.
// Call: node tools/research/anim_export.js <AI-Toolkit dir> <game dir> <frames_by_state.json> <frames_spec.json> <out dir>
const fs = require('fs');
const path = require('path');
const [toolkit, game, framesFile, specFile, outDir] = process.argv.slice(2);
const { readGm1, tgxToRgba } = require(path.resolve(toolkit, 'src', 'node', 'gm1.js'));
const { encodeRgbaPng } = require(path.resolve(toolkit, 'src', 'node', 'pixel-image.js'));

const frames = JSON.parse(fs.readFileSync(framesFile, 'utf8'));
const spec = JSON.parse(fs.readFileSync(specFile, 'utf8'));
const cache = {};
function gm(file) {
  if (!cache[file]) {
    const buf = fs.readFileSync(path.join(game, file));
    cache[file] = { g: readGm1(buf), type: buf.readUInt32LE(20) };
  }
  return cache[file];
}
const manifest = {};
for (const [worker, rows] of Object.entries(frames)) {
  if (worker.startsWith('_') || !Array.isArray(rows)) continue;
  const pal = (spec.workers[worker] || {}).palette;
  for (const r of rows) {
    if (!r.facing_rows || !r.gm1) continue;
    const { g, type } = gm(r.gm1);
    const seq = r.sequences && r.sequences.length ? r.sequences.flat() : r.facing_rows[0].map((_, i) => i);
    const all = r.facing_rows.flat();
    const pics = {};
    for (const n of new Set(all)) {
      const p = g.pictures[n];
      const raw = g.buffer.subarray(g.picturesAt + p.offset, g.picturesAt + p.offset + p.size);
      // animation files (type 2) store palette numbers - the same palette as the strips (frames_spec.json 'palette')
      const palette = type === 2 ? g.palettes[pal !== undefined ? Number(pal) : 0] : undefined;
      pics[n] = { w: p.width, h: p.height, rgba: tgxToRgba(raw, p.width, p.height, palette) };
    }
    const CW = Math.max(...Object.values(pics).map((p) => p.w));
    const CH = Math.max(...Object.values(pics).map((p) => p.h));
    const dirs = [];
    r.facing_rows.forEach((row, f) => {
      const dir = path.join(outDir, worker.toLowerCase(), r.key, 'd' + f);
      fs.mkdirSync(dir, { recursive: true });
      seq.forEach((col, j) => {
        const p = pics[row[col]];
        const img = Buffer.alloc(CW * CH * 4);
        for (let y = 0; y < p.h; y += 1) {
          for (let x = 0; x < p.w; x += 1) {
            const s = (y * p.w + x) * 4, d = ((y + CH - p.h) * CW + x) * 4;
            for (let c = 0; c < 4; c += 1) img[d + c] = p.rgba[s + c];
          }
        }
        fs.writeFileSync(path.join(dir, String(j).padStart(4, '0') + '.png'), encodeRgbaPng(CW, CH, img));
      });
      dirs.push('d' + f);
    });
    manifest[worker.toLowerCase() + '/' + r.key] = { frames: seq.length, dirs, ticks_per_step: r.ticks_per_step || 0, w: CW, h: CH,
      step_unit: r.gm1.startsWith('gm/anim_') ? 'building updates' : 'ticks' };
  }
}
fs.writeFileSync(path.join(outDir, 'manifest.json'), JSON.stringify(manifest, null, 1));
console.log('animations', Object.keys(manifest).length);
