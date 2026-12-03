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
  for (const t of [...(b.gfx || []), ...(b.worker_gfx || [])]) {
    const buf = fs.readFileSync(path.join(game, t));
    const w = buf.readUInt32LE(0), h = buf.readUInt32LE(4); // .tgx: width, height, then the TGX stream
    const f = path.basename(t, '.tgx') + '.png';
    fs.writeFileSync(path.join(dir, f), pngRgba(w, h, tgxNachRgba(buf.subarray(8), w, h, null)));
    const worker = (b.worker_gfx || []).includes(t);
    files.push({ file: slug + '/' + f, what: worker ? 'worker sketch picture' : 'help / sketch picture', source: t, w, h });
  }
  result[name] = files;
}
fs.writeFileSync(path.join(outDir, 'building_pictures.json'), JSON.stringify(result, null, 1));
console.log(JSON.stringify(result));
