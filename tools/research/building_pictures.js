// Exports the pictures of a building for the SHC wiki: the building on the map (built from its diamond tiles with the VillageStudio
// reader - no second way) and the big help / sketch pictures from gfx/*.tgx (Daniel 01.12.2026 21:03: "oben Gebaeude - Aussehen ...").
// Call: node tools/research/building_pictures.js <VillageStudio lib dir> <game dir> <buildings_spec.json> <out dir>
const fs = require('fs');
const path = require('path');
const [vsLib, game, specFile, outDir] = process.argv.slice(2);
const { leseGm1, ganzesGebaeude, tgxNachRgba, pngRgba } = require(path.resolve(vsLib, 'gm1.js'));

const spec = JSON.parse(fs.readFileSync(specFile, 'utf8')).buildings;
const result = {};
for (const [name, b] of Object.entries(spec)) {
  const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, '_');
  const dir = path.join(outDir, slug);
  fs.mkdirSync(dir, { recursive: true });
  const files = [];
  if (b.map_picture) {
    const g = leseGm1(fs.readFileSync(path.join(game, b.map_picture.gm1)));
    const pic = ganzesGebaeude(g, b.map_picture.start);
    if (!pic) throw new Error(name + ': no building at ' + b.map_picture.gm1 + ' #' + b.map_picture.start);
    const f = 'map.png';
    fs.writeFileSync(path.join(dir, f), pngRgba(pic.breite, pic.hoehe, pic.rgba));
    files.push({ file: slug + '/' + f, what: 'on the map', source: b.map_picture.gm1 + ' #' + b.map_picture.start, w: pic.breite, h: pic.hoehe });
  }
  // where the confirmed map picture differs from the code's start picture: both other pictures with the reason
  // (tools/research/map_picture_check.py, Daniel 03.12.2026 18:07)
  if (b.map_check) {
    const c = b.map_check;
    for (const [f, gm, start, en, de] of [
      ['map_code.png', c.code_gm1, c.code_start, 'code start picture: ' + c.what, 'Startbild des Codes: ' + c.what_de],
      ['map_active.png', c.active_gm1, c.active_start, 'in use (visuallyActiveSpriteIDOffsets)', 'in Betrieb (visuallyActiveSpriteIDOffsets)'],
      ['map_confirmed.png', c.conf_gm1, c.conf_start, 'earlier confirmed, not from the code: ' + c.what, 'früher bestätigt, nicht aus dem Code: ' + c.what_de],
    ]) {
      if (start === null || start === undefined || (start === b.map_picture.start && gm === b.map_picture.gm1)) continue;
      const pic = ganzesGebaeude(leseGm1(fs.readFileSync(path.join(game, gm))), start);
      if (!pic) throw new Error(name + ' map check: no building at ' + gm + ' #' + start);
      fs.writeFileSync(path.join(dir, f), pngRgba(pic.breite, pic.hoehe, pic.rgba));
      files.push({ file: slug + '/' + f, what: en, what_de: de, source: gm + ' #' + start, w: pic.breite, h: pic.hoehe });
    }
  }
  // every variant of a garden, statue, shrine, cesspit (tools/research/fear_variants.py, Daniel 03.12.2026 08:11)
  for (const v of b.variants || []) {
    const g = leseGm1(fs.readFileSync(path.join(game, v.gm1)));
    const pic = ganzesGebaeude(g, v.start);
    if (!pic) throw new Error(name + ' variant ' + v.n + ': no building at ' + v.gm1 + ' #' + v.start);
    const f = 'variant_' + v.n + '.png';
    fs.writeFileSync(path.join(dir, f), pngRgba(pic.breite, pic.hoehe, pic.rgba));
    files.push({ file: slug + '/' + f, what: 'variant ' + v.n + ': ' + v.name_en, what_de: 'Fassung ' + v.n + ': ' + v.name_de,
      source: v.gm1 + ' #' + v.start + ', ' + v.mapper + ' (' + v.name_source + ')', w: pic.breite, h: pic.hoehe });
  }
  // parts the game places together with the building (tools/research/built_along.py, Daniel 03.12.2026 17:45)
  for (const v of b.parts || []) {
    const g = leseGm1(fs.readFileSync(path.join(game, v.gm1)));
    const pic = ganzesGebaeude(g, v.start);
    if (!pic) throw new Error(name + ' part ' + v.type + ': no building at ' + v.gm1 + ' #' + v.start);
    const f = 'part_' + v.n + '.png';
    fs.writeFileSync(path.join(dir, f), pngRgba(pic.breite, pic.hoehe, pic.rgba));
    files.push({ file: slug + '/' + f, what: 'built along: ' + v.name_en + ' (' + v.size + 'x' + v.size + ')',
      what_de: 'wird mitgebaut: ' + v.name_de + ' (' + v.size + 'x' + v.size + ')',
      source: v.gm1 + ' #' + v.start + ', ' + v.type + ' (' + v.source + ')', w: pic.breite, h: pic.hoehe });
  }
  for (const t of [...(b.gfx || []), ...(b.worker_gfx || [])]) {
    const buf = fs.readFileSync(path.join(game, t));
    const w = buf.readUInt32LE(0), h = buf.readUInt32LE(4); // .tgx: width, height, then the TGX stream
    const f = path.basename(t, '.tgx') + '.png';
    fs.writeFileSync(path.join(dir, f), pngRgba(w, h, tgxNachRgba(buf.subarray(8), w, h, null)));
    const worker = (b.worker_gfx || []).includes(t);
    files.push({ file: slug + '/' + f, what: worker ? 'worker sketch picture' : 'help / sketch picture', source: t, w, h });
  }
  // variants that exist only as a type and a help picture (keep 4 / keep 5 at the Stronghold, tools/research/built_along.py)
  for (const v of b.keep_variants || []) {
    const buf = fs.readFileSync(path.join(game, v.gfx));
    const w = buf.readUInt32LE(0), h = buf.readUInt32LE(4);
    const f = path.basename(v.gfx, '.tgx') + '.png';
    fs.writeFileSync(path.join(dir, f), pngRgba(w, h, tgxNachRgba(buf.subarray(8), w, h, null)));
    files.push({ file: slug + '/' + f, what: v.what, what_de: v.what_de, source: v.gfx, w, h });
  }
  result[name] = files;
}
fs.writeFileSync(path.join(outDir, 'building_pictures.json'), JSON.stringify(result, null, 1));
console.log(JSON.stringify(result));
