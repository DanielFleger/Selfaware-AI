// Exports the pictures of the in-game build menu for the SHC wiki navigation (Daniel 01.12.2026 20:34/20:35: the game's own UI
// graphics, "die schriftrolle und eben das ausgerollte blatt mit dem muster darunter ... erstmal nur die gebaeude und die eben schon
// auf den 9 reitern"). Reads data/research/shc_wiki/build_menu.json (tools/research/build_menu_read.py), writes one PNG per used
// picture (normal + hover) and the menu panel, plus nav_assets.json with every file and its source.
// Uses the AI-Toolkit GM1 reader and PNG writer - no second way.
// Call: node tools/research/build_menu_assets.js <AI-Toolkit dir> <game dir> <build_menu.json> <out dir>
const fs = require('fs');
const path = require('path');
const [toolkit, game, menuJson, outDir] = process.argv.slice(2);
const { readGm1, tgxToRgba } = require(path.resolve(toolkit, 'src', 'node', 'gm1.js'));
const { encodeRgbaPng } = require(path.resolve(toolkit, 'src', 'node', 'pixel-image.js'));

const PANEL_GM = 'gm/face800-blank.gm1'; // source: picture 0 of this file is the whole build-menu panel, 800x150 (seen 01.12.2026)
const PANEL_PICTURE = 0; // source: same check - pictures 1..5 are the other panels (status, map editor, army, ...)
const PANEL_TOP = 450; // source: 600 (screen height of the 800x600 menu) - 150 (panel height); tabs at y 565 sit on its slot row

const cache = {};
function gm(file) {
  if (!cache[file]) {
    const buf = fs.readFileSync(path.join(game, file));
    cache[file] = { g: readGm1(buf), type: buf.readUInt32LE(20) };
  }
  return cache[file];
}
function rgbaOf(file, index) {
  const { g, type } = gm(file);
  if (index < 0 || index >= g.count) throw new Error(file + ' has no picture ' + index);
  const p = g.pictures[index];
  const raw = g.buffer.subarray(g.picturesAt + p.offset, g.picturesAt + p.offset + p.size);
  // interface files (type 1) store 16-bit colours, animation files (type 2) palette numbers
  return { w: p.width, h: p.height, rgba: tgxToRgba(raw, p.width, p.height, type === 2 ? g.palettes[0] : undefined) };
}
const written = {};
function save(file, index) {
  const name = path.basename(file, '.gm1') + '_' + index + '.png';
  if (!written[name]) {
    const { w, h, rgba } = rgbaOf(file, index);
    fs.writeFileSync(path.join(outDir, name), encodeRgbaPng(w, h, rgba));
    written[name] = { file, index, w, h };
  }
  return name;
}

fs.mkdirSync(outDir, { recursive: true });
const menu = JSON.parse(fs.readFileSync(menuJson, 'utf8'));

// panel: cut at the first column right of the parchment where the green map frame starts (measured on the picture itself)
const panel = rgbaOf(PANEL_GM, PANEL_PICTURE);
let cut = panel.w;
for (let x = Math.floor(panel.w / 2); x < panel.w; x += 1) {
  let green = 0;
  for (let y = 0; y < panel.h; y += 1) {
    const i = (y * panel.w + x) * 4;
    const [r, g, b] = [panel.rgba[i], panel.rgba[i + 1], panel.rgba[i + 2]];
    if (g > r + 15 && g > b + 15) green += 1;
  }
  if (green > panel.h / 3) { cut = x; break; }
}
const panelName = save(PANEL_GM, PANEL_PICTURE);
// right end of the green map frame: last column after the cut where over a third of the pixels are still green
let mapEnd = cut;
for (let x = cut; x < panel.w; x += 1) {
  let green = 0;
  for (let y = 0; y < panel.h; y += 1) {
    const i = (y * panel.w + x) * 4;
    if (panel.rgba[i + 1] > panel.rgba[i] + 15 && panel.rgba[i + 1] > panel.rgba[i + 2] + 15) green += 1;
  }
  if (green > panel.h / 3) mapEnd = x + 1; else if (mapEnd > cut) break;
}
// side filler: the game's own edge picture for wide screens (Daniel 01.12.2026 20:55: "die seiten machen sodass es die seite
// ausfuellt"); gfx/edge2560l.tgx is plain repeating arches, its right twin starts with the book, so both sides use the left one
const EDGE_TGX = 'gfx/edge2560l.tgx'; // source: ls gfx (edge1024l..edge2560l), picture looked at 01.12.2026
const eb = fs.readFileSync(path.join(game, EDGE_TGX));
const ew = eb.readUInt32LE(0), eh = eb.readUInt32LE(4);
fs.writeFileSync(path.join(outDir, 'edge2560l.png'), encodeRgbaPng(ew, eh, tgxToRgba(eb.subarray(8), ew, eh)));
written['edge2560l.png'] = { file: EDGE_TGX, index: 0, w: ew, h: eh };

function pics(item) {
  const p = item.picture;
  if (!p || p.index < 0) return null;
  const normal = save(p.gm1, p.index);
  // no hover picture in the button table (extra_states < 1): the page brightens the normal picture instead (Daniel 20:34 "wird
  // etwas heller"); the game shows no hover change there
  const hover = p.extra_states >= 1 ? save(p.gm1, p.index + 1) : null;
  return { normal, hover, w: written[normal].w, h: written[normal].h };
}
function tabPics(t) {
  const r = pics(t);
  // the open tab: picture + 2 (rest_043.txt:24-26 and :237, renderGM(gm, pic + 2))
  if (r) r.active = save(t.picture.gm1, t.picture.index + 2);
  return r;
}
// the fixed part of the bar (red cloth buttons, slate, shield, map buttons): pictures and positions from the exe records
// (build_menu.json 'fixed'), which of them the wiki draws from bar_fixed.json; positions turned into panel pixels (menu y - PANEL_TOP)
const barFixed = JSON.parse(fs.readFileSync(path.join(path.dirname(menuJson), 'bar_fixed.json'), 'utf8'));
const fixedOut = barFixed.show.map((f) => {
  const rec = (menu.fixed || []).find((r) => r.mapper === f.cb);
  if (!rec || !rec.picture) throw new Error('bar: no menu record with callback ' + f.cb);
  const normal = save(rec.picture.gm1, rec.picture.index);
  const hover = rec.picture.extra_states >= 1 ? save(rec.picture.gm1, rec.picture.index + 1) : null;
  const { w, h } = written[normal];
  return { ...f, menu_record: rec.menu_record, normal, hover, w, h, x: rec.position.x, y: rec.position.y - PANEL_TOP };
});
// check against the panel picture: the red cloth has four transparent holes, each button must end on its hole's last row
const alpha = (x, y) => panel.rgba[(y * panel.w + x) * 4 + 3];
const cloth = fixedOut.filter((f) => ['navkey', 'navinfo', 'navx', 'navundo'].includes(f.id));
for (const f of cloth) {
  const mid = f.x + Math.floor(f.w / 2);
  const bottom = f.y + f.h - 1;
  if (!(alpha(mid, bottom) < 128 && alpha(mid, bottom + 1) >= 128)) {
    throw new Error('bar: ' + f.id + ' does not end on a hole of the panel (x ' + mid + ', y ' + bottom + ')');
  }
}
const out = {
  _about: 'pictures of the in-game build menu, exported by tools/research/build_menu_assets.js from build_menu.json',
  panel: { file: panelName, source: PANEL_GM + ' picture ' + PANEL_PICTURE, width: panel.w, height: panel.h,
    cut_x: cut, cut_rule: 'first column right of the middle where over a third of the pixels are green (map frame)', top: PANEL_TOP,
    map_end_x: mapEnd, map_rule: 'last column of that green run - the map stays an empty placeholder (Daniel 01.12.2026 20:55)' },
  edge: { file: 'edge2560l.png', source: EDGE_TGX, width: ew, height: eh },
  fixed: fixedOut,
  tabs: menu.tabs.map((t) => ({ ...t, png: tabPics(t) })),
  background_opens: menu.background_opens || {},
  groups: {},
};
for (const [id, items] of Object.entries(menu.groups)) {
  out.groups[id] = items.filter((i) => i.mapper >= 0).map((i) => ({ ...i, png: pics(i) }));
}
out.files = written;
fs.writeFileSync(path.join(outDir, 'nav_assets.json'), JSON.stringify(out, null, 1));
console.log('pictures', Object.keys(written).length, 'panel cut at x', cut, 'of', panel.w);
