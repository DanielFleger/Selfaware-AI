// A match of which only the lives were written down (ai/eye/lives.py), in the game's own pictures: for a tick of it the records and layers
// are made that Sight (pictures.js) else gets out of the game's memory, and Sight draws them like any others. Who was where and did what
// comes from the recording, the ground from the file of the map, and what somebody or something looks like in that from the catalogue
// ai/catalog/looks.json (made by looks.py from the game's code and from saved games). What nobody wrote down is not made up: arrows, flames
// and smoke are missing. At which picture somebody who stands began is not known either: his row begins with what he does.
'use strict';
const replaysOf = (Sight, AT) => {
  const SIZE = 400, TILES = 80400, PLACE = 10000, LAYERS = ['gfx', 'side', 'edge', 'wallSide', 'sideRows', 'misc', 'logic', 'growth'], TURN = [[0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1]], AROUND = [[0, -1], [1, 0], [0, 1], [-1, 0]];
  const BYTES = {unit: 0x35c, building: 0x298, tree: 0x84};  // a record up to its last field in AT
  // how a walking one goes through its pictures: [steps, from one to the next]. source: updateUnits 0x0053D3E0, by loopAnimationType
  const LOOPS = {16: [16, 8], 21: [16, 8], 14: [7, 16], 18: [18, 8], 24: [24, 8], 8: [8, 16], 9: [8, 8], 12: [12, 8], 17: [16, 1]}, STEPS = 8, AROUND_IT = 8;  // a tile is walked in eight steps. source: processUnitMove 0x00578C40
  // the stretches of a life's DRAWN bytes in the record of a building. source: looks.py
  const DRAWN = [[0x0, 8], [0xc, 4], [0x1c, 12], [0x34, 20], [0x60, 44], [0x9e, 36], [0x102, 2], [0x118, 4], [0x292, 6]];
  const DOOR = [71, 72, 73];  // left, right and middle part of a keep's entrance. # source: BuildingType.hpp
  const PILE = 10, INN = 22, GATES = [45, 46], BRIDGE = 49, APPLE = 15, UNDER_GATE = -90;  // source: BuildingType.hpp; the last from 48 people in gates of 35 saved games
  const WALLS = {7: 'wall', 17: 'wall', 18: 'wall', 16: 'crenel'}, MOAT = 4, PLANNED = 15;  // what a tile looks like. source: ai/eye/scene.py LOOKS
  const PLAN = 0x4000, GRASS = 0x8000;  // # source: Logic1.hpp
  const HIDDEN = 255, BEFORE = [1, 2, 3, 4, 5, 6, 7, 8].map(k => [k, k]);  // the tiles that may hide one: straight before it on the screen. # source: updateLogicAndMiscDisplayLayers 0x004F70F0
  const PILED = 2, TREE = 0x2000, FIELD = 0x3000000, CLOSE = 0x13002e00;  // # source: Logic1.hpp; CLOSE: building, keep, tree, field, crenellation, stairs
  const LATER = 0x10, PASSED = 10;  // # source: MiscDisplay.hpp; gatePassageCountdown in updateUnitFadeAndVisibilityNearStructures
  const SMALL = new Set([0, 6, 20, 51, 55, 56, 66, 67, 68]), THICK = new Set([41, 42, 43, 44, 45, 46, 47, 75, 76, 77, 78]);  // # source: DAT_BuildingDefinedData.cpp, BuildingFlag1Defaults that are 0 and BuildingFlag2Defaults that are 1
  const BY_WALL = [[1, 1], [2, 2], [0, 1], [1, 0]], BY_HOUSE = [[1, 1], [0, 1], [1, 0], [1, 2], [2, 1], [2, 2], [2, 3], [3, 2], [3, 3]];  // # source: updateLogicAndMiscDisplayLayers 0x004F70F0
  const CHAINS = [79, 80, 77, 78];  // of a lowered bridge, by its direction. # source: UpdateDrawBridge.cpp
  const UNSEEN = 31, WORKS = 4, OPEN = 5;  // # source: renderBlendStrength of what is not to be seen, animAdvanceThrottle of the houses, updateVisuallyActiveState 0x00410290
  const QUARRY = [[1, 1, 2], [2, 122, 0], [3, 123, 1], [4, 193, 3]];  // those who wait for the others: [place, picture, from how many men on]. # source: UpdateQuarry.cpp
  const OVEN = 134, HEAT = [24, 20, 16, 12, 16, 20, 24];  // how the smoke of the smelter fades, by its picture. # source: UpdateIronMine.cpp
  // the hovels of a player go round through these looks in the order he builds them. # source: placeWorkshopOrHovel 0x00506BD0; the pictures from 541 hovels of 35 saved games
  const HOVEL = 1, HOVELS = [70764, 70780, 70796, 70812, 71191, 71207, 71223];  // # source: the line above
  // 100 ms between normal sway images at the documented 40 ticks/s game speed.
  const SWAY_TICKS = 4;
  // source: UpdateAppleTree, apple tree stage boundaries and sprite banks (checked against the local saves).
  const APPLE_IMAGES = [0, 25, 75, 50, 75, 75], APPLE_UNRIPE = [40, 80, 580, 880];
  const APPLE_COLOURS = [6, 7];  // the common palette variations of the planted trees in the local saves
  const BUILT_WALL = 0x40000b00;  // Logic1.hpp: wall, crenellation, stairs and moat
  const common = values => {
    const counts = new Map();
    for (const value of values) counts.set(value, (counts.get(value) || 0) + 1);
    return [...counts].sort((a, b) => b[1] - a[1])[0]?.[0];
  };
  // the first picture of a tree by the logs it has, and of the others. source: 35 saved games, every tree of them
  const GROWN = [[5, 0], [3, 25], [2, 50], [0, 75]], FALLS = [101, 109], LIES = 112, WITHERED = 146;
  const upTo = (list, t, of = one => one) => { let a = 0, z = list.length; while (a < z) { const m = a + z >> 1; of(list[m]) <= t ? a = m + 1 : z = m; } return a - 1; };
  const first = one => one[0], turnOf = (dx, dy) => TURN.findIndex(([x, y]) => x === Math.sign(dx) && y === Math.sign(dy));
  const NORTH_HOUSES = new Set([1, 11, 12, 13, 14, 16, 17, 18, 24]);  // the ordinary square buildings in looks.north_tiles
  const ROOF = 0x10000000, BUILDING = 0x400, WALL = 0x100, STAIRS = 0x800;  // Logic1.hpp
  const MOUNTED = new Set([28, 43, 74]);  // UnitType.hpp: knight, merchant horse and horse archer
  const PEASANT = 1, CAMPFIRE = 8;  // UnitType.hpp and UnitState_Peasant.hpp (WAITING_AT_CAMPFIRE)
  const HORSE_ARCHER = 74;  // source: UnitType.hpp, UT_A_HARCHER
  const FIGHTS = new Set(['fights', 'shoots', 'works', 'breaks', 'digs', 'fills', 'loads', 'climbs']);
  // UnitState.hpp and UpdateLord/UpdateSpearman: the last pose remains while the game fades it over 32 updates.
  const DISAPPEAR = 110, FIRST_DEATH = 111, LAST_DEATH = 116, CORPSE = 117, FADE_TICKS = 32;
  const FADES = 109, AT_A_DOOR = 24;  // # source: UnitState.hpp US_FADE_IN_OR_OUT; in three matches a door took 15 to 19 ticks, a new trade or a siege tent 30 to 36
  const LONG_SHOT = 100, ABOVE = 70;  // # source: UnitsStateConstants.hpp, ShotAimElevation; the first in eighths of a tile
  const falling = state => state >= FIRST_DEATH && state <= LAST_DEATH;
  const STAIRWAYS = new Set([75, 76, 77, 78]);  // in these towers the tower itself says where people are held back. # source: UpdateTower2.cpp to UpdateTower5.cpp
  const states = new Map();  // what a key of the lives says about the state
  const stateOf = did => { if (!did) return 0; let state = states.get(did[1]); if (state === undefined) states.set(did[1], state = +(did[1].split('|')[1] ?? 0)); return state; };
  // where the state somebody is in at the d-th thing he did began; kept for every life, for some do a thousand things in one state
  const phases = new WeakMap();
  const phaseStart = (did, d) => {
    let began = phases.get(did); if (!began) phases.set(did, began = []);
    for (let i = began.length; i <= d; i++) began.push(i && stateOf(did[i]) === stateOf(did[i - 1]) ? began[i - 1] : i);
    return began[d];
  };
  const kindOf = did => did[1].slice(0, did[1].indexOf('|'));
  const stillPicture = ([frames, every, from, turns, step], turn, elapsed, once) => {
    const frame = Math.floor(elapsed / every);
    return from + turns[turn] + frames[once ? Math.min(frames.length - 1, frame) : frame % frames.length] * step;
  };
  // one movement after the other, and then others again and again; without others he keeps the last picture
  const along = ([once, again], turn, elapsed) => {
    const walk = rows => { for (const row of rows) { const long = row[0].length * row[1]; if (elapsed < long) return stillPicture(row, turn, elapsed); elapsed -= long; } };
    const first = walk(once); if (first !== undefined) return first;
    if (!again.length) return stillPicture(once[once.length - 1], turn, Infinity, true);
    elapsed %= again.reduce((sum, row) => sum + row[0].length * row[1], 0); return walk(again);
  };
  const chosen = (lot, ways, u, aims) => ways[lot === 'aim' ? Math.min(aims, ways.length - 1) : u[lot] & ways.length - 1];
  // how long he only stands before he sits down. The lot the game gives everybody at his birth is in no recording; his own number stands for it
  const restOf = ({rests: [every, mask, times, plus], ahead}, u) => Math.max(0, (u.uid & mask) * times + plus - (u.nr & ahead)) * every;
  // what looks.py COURSES tells of somebody who stands or shoots; null while he only stands there
  const coursePicture = (its, u, turn, elapsed, {aims = 0, seats = true, sat = false} = {}) => {
    let way = chosen(its.lot, seats || !its.wall ? its.of : its.wall, u, aims);
    if (its.rests) { const rest = restOf(its, u); if (!seats || elapsed < rest) return null; elapsed -= rest; } else if (its.ahead) elapsed += (u.nr & its.ahead) * (way[0][0] || way[1][0])[1];
    if (sat && its.up) way = [[its.up, ...way[0]], way[1]];
    return along(way, turn, elapsed);
  };
  // the same for somebody of whom only the picture he shows is known: the one he shows a while later
  const courseFrom = (its, u, turn, picture, gone) => {
    const own = chosen(its.lot, its.of, u, 0);
    for (const way of [own, ...its.of, ...its.wall || []]) { let elapsed = 0; for (const [frames, every, from, turns, step] of way.flat()) { const now = frames.findIndex(frame => from + turns[turn] + frame * step === picture); if (now >= 0) return along(way, turn, elapsed + now * every + gone); elapsed += frames.length * every; } }
    return picture;
  };
  // of several movements the ones that are more than the picture they end with; the game shows that one for a tick
  const lively = [new WeakMap(), new WeakMap()], movements = (rows, least) => { const kept = lively[least - 1]; let most = kept.get(rows); if (!most) { most = rows.filter(one => new Set(one[0]).size > least); kept.set(rows, most = most.length ? most : rows); } return most; };
  const fallPicture = (look, turn, elapsed) => {
    const row = look.still[0], [frames, every] = row;
    if (elapsed >= frames.length * every && look.end !== undefined) return look.end;
    return stillPicture(row, turn, elapsed, true);
  };

  // what both have in common: where somebody is between two tiles, which picture he shows, and the trees in the wind
  class Acted extends Sight {
    constructor(tables, looks) { super(tables); this.looks = looks; this.stays = new Map(); this.kept = new WeakMap(); this.swaying = []; this.treeClock = null; }
    on(x, y) { return y >= 0 && y < SIZE && x >= this.rows[3 * y] && x < this.rows[3 * y] + (y < 200 ? 2 * y + 2 : 2 * (400 - y)) ? this.tile(x, y) : -1; }
    // how long he takes for a tile just there: the middle of the steps around it, for some of them have a rest in them
    pace(l, i) {
      const all = []; for (let k = Math.max(1, i - AROUND_IT); k <= Math.min(l.ticks.length - 1, i + AROUND_IT); k++) all.push(l.ticks[k] - l.ticks[k - 1]);
      return all.length ? all.sort((a, b) => a - b)[all.length >> 1] : 32;
    }
    // where he is between two tiles: {turn, off: from the middle of his tile, -1/2 to 1/2, went: tiles walked so far}. The lives tell when the
    // number of his tile changes, which is half way from one to the next
    place(l, t, means) {
      const i = upTo(l.ticks, t), had = this.stays.get(l.uid);
      const stay = had && had.i === i && had.many === l.did.length && had.tiles === l.ticks.length ? had : this.stay(l, i, means);
      const {T, next, came, goes, into, out} = stay;
      if (came >= 0 && t < T + into) { const p = (t - T) / into; return {turn: came, off: p / 2 - 0.5, went: i - 0.5 + p / 2}; }
      if (goes >= 0 && out > 0 && t >= next - out) { const p = (t - next + out) / out; return {turn: goes, off: p / 2, went: i + p / 2}; }
      return {turn: came, off: 0, went: i};
    }
    // Who only thinks for a moment or does what has no pictures of its own keeps those of what he did before: the number of the doing he is drawn
    // by. source: updateUnits, the picture is only reckoned anew from what a state sets
    drawnBy(l, d) {
      let own = this.kept.get(l.did); if (!own) this.kept.set(l.did, own = []);
      for (let i = own.length; i <= d; i++) {
        const did = l.did[i], state = stateOf(did), had = state && (this.looks.people[kindOf(did)]?.states[state] || falling(state) || state === CORPSE || state === DISAPPEAR);
        own.push(had || !i || kindOf(l.did[i - 1]) !== kindOf(did) ? i : own[i - 1]);
      }
      return own[d];
    }
    // since when he has been at it: thinking in between does not count
    since(l, d) {
      for (let s = phaseStart(l.did, d); ; s = phaseStart(l.did, s)) {
        if (!s || stateOf(l.did[s - 1])) return l.did[s][0];
        const before = phaseStart(l.did, s - 1) - 1;
        if (before < 0 || stateOf(l.did[before]) !== stateOf(l.did[d]) || kindOf(l.did[before]) !== kindOf(l.did[d])) return l.did[s][0];
        s = before;
      }
    }
    // whether he is inside something at his d-th doing: where he is never to be seen, or after he has faded away and shows nothing new
    inside(l, d) {
      const P = this.looks.people[kindOf(l.did[d])], state = stateOf(l.did[d]); if (!P || P.hidden.includes(state)) return true;
      const s = phaseStart(l.did, d); if (state && P.states[state] || !s || stateOf(l.did[s - 1]) !== FADES) return false;
      return kindOf(l.did[d]) === kindOf(l.did[s - 1]) && !this.comes(l, phaseStart(l.did, s - 1));
    }
    comes(l, s) { return !s || this.inside(l, s - 1); }
    // How far he has faded away, 0 to FADE_TICKS. source: UpdateAssassin and UpdatePeasant, US_FADE_IN_OR_OUT (one a tick, at a door two) and
    // isDisappearingUnk: with his new trade he comes back as he went
    faded(l, d, t) {
      const state = stateOf(l.did[d]), s = phaseStart(l.did, d);
      if (state === FADES) {
        let next = d + 1; while (next < l.did.length && stateOf(l.did[next]) === FADES) next++;
        const since = l.did[s][0], long = (l.did[next]?.[0] ?? l.gone ?? Infinity) - since, gone = Math.min(FADE_TICKS - 1, (t - since) * (long < AT_A_DOOR ? 2 : 1));
        return Math.floor(this.comes(l, s) ? FADE_TICKS - gone : gone);
      }
      if (state || !s || stateOf(l.did[s - 1]) !== FADES) return 0;
      const turned = l.been[upTo(l.been, t, first)][0]; return Math.max(0, Math.floor(FADE_TICKS - (turned > l.did[s - 1][0] ? t - turned : 0)));
    }
    // his stay on the i-th of his tiles: since T, until `next`; the first `into` ticks he still comes, the last `out` ticks he goes already
    stay(l, i, means) {
      const T = l.ticks[i], next = l.ticks[i + 1], 
        // who shoots, fights or thinks may be on his way all the same: the third part of what he does tells it
        walks = d => { if (d < 0 || falling(stateOf(l.did[d]))) return false; if (l.did[d][1].split('|')[2] === '1') return true; const m = means[l.did[this.drawnBy(l, d)][1]]; return !!m && (m.body === 'walks' || m.body === 'climbs'); };
      const step = (a, b) => { if (a === undefined || b === undefined) return -1; const dx = b % SIZE - a % SIZE, dy = Math.floor(b / SIZE) - Math.floor(a / SIZE); return Math.abs(dx) > 1 || Math.abs(dy) > 1 ? -1 : turnOf(dx, dy); };
      const came = step(l.tiles[i - 1], l.tiles[i]), goes = step(l.tiles[i], l.tiles[i + 1]), half = this.pace(l, i) / 2;
      let stops = Infinity, starts = T; const d = upTo(l.did, T, first), end = next ?? Infinity;
      if (!walks(d)) { stops = T; starts = null; }
      for (let k = d + 1; k < l.did.length && l.did[k][0] < end; k++) { if (!walks(k)) { stops = Math.min(stops, l.did[k][0]); starts = null; } else if (starts === null) starts = l.did[k][0]; }
      const whole = stops === Infinity && next !== undefined, into = whole ? (next - T) / 2 : Math.min(half, end - T), out = whole ? (next - T) / 2 : Math.min(half, end - Math.max(T + (came < 0 ? 0 : into), starts ?? end));
      const stay = {i, many: l.did.length, tiles: l.ticks.length, T, next, came, goes, into, out};
      this.stays.set(l.uid, stay); return stay;
    }
    picture(P, look, {u, turn, body, moves, went, since, t, how}) {
      const walk = (look.wares && look.wares[u.load]) || look.walk || P.walk;
      if (look.course && !moves) { const p = coursePicture(look.course, u, turn, t - since, how); if (p !== null) return p; }
      let rows = look.course ? null : look.still || (look.walk ? null : P.still);
      // who stands in a state that only has steps keeps the one he stopped with. source: updateUnits, loopFrame16 only goes on with processUnitMove
      if (walk && (moves || !rows)) { const [many, next] = LOOPS[walk[0]] || LOOPS[16]; return walk[1] + (walk[0] === 17 ? turn * 16 : turn) + Math.round(went * STEPS) % many * next; }
      if (!rows) return 0;
      rows = movements(rows, look.once || FIGHTS.has(body) ? 2 : 1);
      return stillPicture(rows[u.uid % rows.length], turn, t - since, look.once);
    }

    // Replay sway is tied to the selected tick. A saved snapshot keeps its actual pose.
    movers(f, ...rest) {
      if (this.treeClock !== null && f.how.trees) {
        const v = this.trees.view, row = this.looks.sways, step = Math.floor(this.treeClock / SWAY_TICKS);
        for (const [at, from, own] of this.swaying) v.setInt32(at + AT.tree.spriteFrame, from + row[(step + own) % row.length], true);
      }
      super.movers(f, ...rest);
    }
  }

  class Replay extends Acted {
    // `looks`: the catalogue; `map`: the answer of the server for the file of the map, in the form of Sight.take
    constructor(tables, looks, map) {
      super(tables, looks); this.take(map);
      this.base = {}; for (const name of [...LAYERS, 'height']) this.base[name] = this[name].slice();
      this.damage = new Uint8Array(TILES);
      const T = AT.tree, v = this.trees.view; this.planted = new Map();  // the scenery stands in the map as it does in the match
      for (let n = 0; n < this.trees.many; n++) { const at = n * this.trees.size; if (v.getInt16(at + T.state, true)) this.planted.set(v.getInt32(at + T.tile, true), v.getInt32(at + T.spriteFrame, true)); }
      this.things = {view: new DataView(new ArrayBuffer(0)), many: 0, size: this.things.size};
      this.made = null; this.gate = new Map();
      this.cleaned = this.cleanStartingPlots();
      this.worldBase = this.base; this.worldRandom = this.random; this.worldOrganism = this.organism; this.rotation = 0;
      this.site = new Uint16Array(TILES); this.stood = new Map(); this.earth = null;
    }
    cleanStartingPlots() {
      const cleaned = [];
      // the plates between the four parts of a stockpile belong to nobody, and the game takes them away with it
      const plate = (n, x, y) => this.logic[n] & BUILT_WALL && TURN.some(([a, b]) => { const by = this.on(x + a, y + b); return by >= 0 && this.site[by] && this.houses.view.getInt16((this.site[by] - 1) * this.houses.size + AT.building.buildingType, true) === PILE; });
      const remove = (n, x, y) => this.site[n] || this.wallOwners?.[n] && this.logic[n] & BUILT_WALL || plate(n, x, y);
      const clean = (n, x, y) => n >= 0 && this.logic[n] === GRASS && !remove(n, x, y);
      for (let y = 0; y < SIZE; y++) for (let x = this.rows[3 * y]; this.on(x, y) >= 0; x++) {
        const n = this.on(x, y);
        if (!remove(n, x, y)) continue;
        const choices = [];
        for (let r = 1; choices.length < 8 && r <= 16; r++) {
          const add = (dx, dy) => {
            const candidate = this.on(x + dx, y + dy);
            if (clean(candidate, x + dx, y + dy)) choices.push([candidate, (y + dy) * SIZE + x + dx]);
          };
          for (let d = -r; d <= r; d++) { add(d, -r); add(d, r); }
          for (let d = 1 - r; d < r; d++) { add(-r, d); add(r, d); }
        }
        if (!choices.length) continue;
        const [from, square] = choices[(this.random[n] + x + y * SIZE) % choices.length];
        for (const name of [...LAYERS, 'height']) this.base[name][n] = this[name][from];
        cleaned.push([y * SIZE + x, square]);
      }
      return cleaned;
    }
    viewPoint(x, y, turn = this.rotation) {
      const limit = SIZE - 1;
      return [[x, y], [limit - y, x], [limit - x, limit - y], [y, limit - x]][turn];
    }
    worldOn(x, y) { return this.on(...this.viewPoint(x, y)); }
    viewTurn(turn) { return turn < 0 ? turn : (turn + 2 * this.rotation) & 7; }
    rotate(rotation) {
      if (this.rotation === rotation) return;
      this.rotation = rotation; this.stood.clear(); this.earth = null; this.fresh = true;
      const to = new Uint32Array(TILES);
      for (let y = 0; y < SIZE; y++) for (let x = this.rows[3 * y]; this.on(x, y) >= 0; x++) to[this.on(x, y)] = this.worldOn(x, y);
      const turned = array => {
        const sorted = new array.constructor(TILES);
        for (let n = 0; n < TILES; n++) sorted[to[n]] = array[n];
        return sorted;
      };
      this.base = Object.fromEntries(Object.entries(this.worldBase).map(([name, layer]) => [name, turned(layer)]));
      this.random = turned(this.worldRandom); this.organism = turned(this.worldOrganism);
    }
    number_(one) { return one >= PLACE ? this.first[Math.floor(one / PLACE)] + one % PLACE : one; }
    lay(n, tile) { LAYERS.forEach((name, k) => { this[name][n] = name === 'gfx' || name === 'side' || name === 'wallSide' ? this.number_(tile[k]) : tile[k]; }); }

    // the match as it was at tick t. its: {units, houses, plants} of the page's moment(t), `means`: what the keys of the lives mean, `earth`:
    // {ground, height, version} where the recording has them, `where(aim, t)`: the tile of what somebody goes at, `book`: all the lives
    at(t, its, rotation = 0) {
      this.rotate(rotation); this.atWork = this.workers(t, its.units);
      this.build(its);
      this.tick = this.treeClock = t; this.moveHouses(t, its.houses); this.people(t, its); this.plants(t, its);
    }
    room(name, part, many) {
      const size = BYTES[part]; let had = this[name];
      if (had.many !== many || had.size !== size || !had.own) had = this[name] = {view: new DataView(new ArrayBuffer(many * size)), many, size, own: true};
      else new Uint8Array(had.view.buffer).fill(0);
      return had.view;
    }

    // Whether those who stand on a tile are drawn only after the next five rows, so that the ground before them does not cut off their feet: so it is in the
    // open, but not behind something high, which is to cover them. source: updateLogicAndMiscDisplayLayers 0x004F70F0; the same on 2,250,353 of the
    // 2,250,616 tiles of the saved games, nearly all others are the stairs in towers
    heldBack(n, x, y, hidden) {
      const {height, logic} = this, own = height[n]; if (!own || hidden) return this.kindAt(n) === BRIDGE;
      if (logic[n] & CLOSE) return false;
      for (const [a, b] of TURN) { const m = this.on(x + a, y + b); if (m < 0) continue; if (own > 8 && own !== height[m] || logic[m] & TREE) break; if (logic[m] & FIELD) return false; }
      if (BY_HOUSE.slice(0, 3).some(([a, b]) => { const m = this.on(x + a, y + b); return m >= 0 && height[m] > own + 2; })) return false;
      if (logic[n] & WALL) return !BY_WALL.some(([a, b]) => { const m = this.on(x + a, y + b), kind = m < 0 ? 0 : this.kindAt(m); return THICK.has(kind) || kind === PILE && a < 2; });
      return !BY_HOUSE.some(([a, b]) => { const m = this.on(x + a, y + b); return m >= 0 && (logic[m] & (BUILDING | ROOF) && !SMALL.has(this.kindAt(m)) || a !== b && logic[m] & WALL && !(logic[m] & PILED)); });
    }
    // Who goes through a gate is not drawn between its two ends: he would shine through its wall. source: updateUnitFadeAndVisibilityNearStructures and
    // renderMap 0x004E8CF0; in the saved games 17 of 24 under a gate were unseen, the others on the step in or out. There he is seen for 15 frames more
    underGate(l, t) {
      const {i, T, next, came, goes, into, out} = this.stays.get(l.uid), on = k => this.worldOn(l.tiles[k] % SIZE, Math.floor(l.tiles[k] / SIZE)), gate = k => k >= 0 && GATES.includes(this.kindAt(on(k)));
      if (!gate(i) && (t - T >= PASSED || !gate(i - 1) || this.logic[on(i)] & WALL)) return false;
      const steps = next !== undefined && goes >= 0 && t >= next - out && t >= T + into, from = steps ? i : came < 0 ? i : i - 1;
      return ![from, steps ? i + 1 : i].some(k => this.misc[on(k)] & LATER);
    }

    // ---- ground, walls, moats and buildings
    // Only tiles that look different are laid anew: first the ground of the map, then walls and moats, then the buildings in their order.
    build(its) {
      const signs = new Map(), other = new Set(), passages = its.houses.filter(h => h.kind === BRIDGE || GATES.includes(h.kind)).map(h => h.uid).join();
      for (const h of its.houses) {
        const sign = [h.uid, h.owner, this.working(h), this.staffed(h), this.looks.work?.[h.kind]?.clock ? h.staff : 0, h.ware, h.kind === PILE ? h.stock : 0, h.health >= h.most, h.kind, h.variation].join('.') + (h.kind === BRIDGE || GATES.includes(h.kind) ? passages : '');
        signs.set(h.nr, sign); if (this.stood.get(h.nr)?.sign !== sign) other.add(h.nr);
      }
      for (const nr of this.stood.keys()) if (!signs.has(nr)) other.add(nr);
      const tiles = new Set(), leave = nr => { for (const [n] of this.stood.get(nr)?.tiles || []) tiles.add(n); };
      if (this.fresh !== false || !this.earth !== !its.earth) { this.fresh = false; this.stood.clear(); this.earth = null; for (const nr of signs.keys()) other.add(nr); for (let y = 0; y < SIZE; y++) for (let x = this.rows[3 * y]; this.on(x, y) >= 0; x++) tiles.add(this.on(x, y)); this.touchAll(); }
      else if (its.earth && its.earth.version !== this.earth.version) for (const n of this.moved(its.earth)) tiles.add(n);
      if (its.earth && its.earth.version !== this.earth?.version) this.earth = {version: its.earth.version, ground: its.earth.ground.slice(), height: its.earth.height.slice()};
      if (!tiles.size && !other.size) return;
      const most = Math.max(0, ...signs.keys());
      if (!this.houses.own || this.houses.many < most) {
        const had = this.houses.own ? new Uint8Array(this.houses.view.buffer) : []; this.houses = {view: new DataView(new ArrayBuffer(most * BYTES.building)), many: most, size: BYTES.building, own: true};
        new Uint8Array(this.houses.view.buffer).set(had);
      }
      const byNr = new Map(its.houses.map(h => [h.nr, h]));
      for (const nr of other) {
        leave(nr); this.stood.delete(nr); new Uint8Array(this.houses.view.buffer, (nr - 1) * this.houses.size, this.houses.size).fill(0);
        if (byNr.has(nr)) { const stands = this.house(byNr.get(nr), its); if (stands) { stands.sign = signs.get(nr); this.stood.set(nr, stands); leave(nr); } else this.stood.set(nr, {sign: signs.get(nr), tiles: []}); }
      }
      for (const n of tiles) { for (const name of [...LAYERS, 'height']) this[name][n] = this.base[name][n]; this.site[n] = 0; if (its.earth) this.ground_(n, its.earth); }
      this.lively = [];
      for (const h of its.houses) {
        const stands = this.stood.get(h.nr); if (!stands.lively) continue;
        this.lively.push(stands.lively);
        for (const [n, tile, shift, high] of stands.tiles) if (tiles.has(n)) { this.lay(n, tile); this.gfx[n] += shift; this.site[n] = h.nr; if (high !== null) this.height[n] = high; }
      }
      for (const n of this.flanked(tiles)) tiles.add(n);
      for (const n of tiles) this.touch(n);
    }
    // How much of the side of a tile is free, and which tiles are hidden whole behind something high. That follows from the heights before it alone,
    // never from the place a building's sample was taken from. Gives the others that changed with `tiles`. source: updateLogicAndMiscDisplayLayers 0x004F70F0
    flanked(tiles) {
      const near = new Set(tiles), others = [], {height, sideRows, misc} = this;
      if (tiles.size < TILES / 2) for (const n of tiles) {
        const x = this.xs[n], y = this.ys[n];
        for (const [a, b] of [...TURN, ...BY_HOUSE, ...BEFORE]) { const behind = this.on(x - a, y - b); if (behind >= 0) near.add(behind); }
      }
      const high = (x, y) => { const n = this.on(x, y); return n < 0 ? 0 : height[n]; };
      for (const n of near) {
        const x = this.xs[n], y = this.ys[n], own = height[n]; let rows = BEFORE.some(([a, b], k) => own <= high(x + a, y + b) - 16 * (k + 1)) ? HIDDEN : 0, half = 0;
        if (own && !rows) {
          const left = high(x, y + 1), right = high(x + 1, y); rows = Math.max(0, own - Math.min(250, left, right, high(x + 1, y + 1)));
          if (rows) half = (left >= own ? 1 : 0) | (right >= own ? 2 : 0);
        }
        const later = this.heldBack(n, x, y, rows === HIDDEN) || STAIRWAYS.has(this.kindAt(n)) && misc[n] & LATER;
        const seen = (own && rows !== HIDDEN ? misc[n] & ~3 | half : misc[n]) & ~LATER | (later ? LATER : 0);
        if (!tiles.has(n) && (rows !== sideRows[n] || seen !== misc[n])) others.push(n);
        sideRows[n] = rows; misc[n] = seen;
      }
      return others;
    }
    // An older book has no beer activity flag. A staffed inn alone does not establish one.
    staffed(h) { return h.active ?? (h.kind !== INN && h.staff > 0 && h.fares !== 'asleep'); }
    // In a workshop work goes on only while its worker is in it. In the saved games every house with him in it was open, and none without him.
    working(h) { return this.looks.work?.[h.kind]?.rows ? this.atWork.has(h.nr) : this.staffed(h); }
    // {place of a house: since when its worker is at it, and whether he only makes ready}: what he does there names the house
    workers(t, units) {
      this.trades ||= new Map(Object.values(this.looks.work || {}).filter(its => its.rows).map(its => [its.by, its.in])); const found = new Map();
      for (const u of units) {
        const states = this.trades.get(u.kind), {did} = u.life, d = states ? upTo(did, t, first) : -1, k = d < 0 ? -1 : states.indexOf(stateOf(did[d])); if (k < 0) continue;
        if (String(did[d][2])[0] === 'b') found.set(+did[d][2].slice(1), {since: did[phaseStart(did, d)][0], ready: k > 0});
      }
      return found;
    }
    // what is to be seen of the work in a house: [picture, how far it has faded, picture beside]
    workAt(its, {since, ready}, t) {
      const gone = ready ? 0 : t - since, whole = its.rows.reduce((sum, [row]) => sum + row.length, 0), again = its.rows.slice(its.again).reduce((sum, [row]) => sum + row.length, 0);
      let step = Math.floor(gone / WORKS), k = 0; if (step >= whole) { step = (step - whole) % again; k = its.again; }
      while (step >= its.rows[k][0].length) step -= its.rows[k++][0].length;
      const [row, fades, beside] = its.rows[k];
      return [row[step], fades < 0 ? step ? Math.max(0, Math.round(UNSEEN + fades * (WORKS * (step - 1) + gone % WORKS + 1))) : UNSEEN : Math.min(UNSEEN, fades * step), beside];
    }
    // the tiles whose ground has changed since the last time, and their neighbours: a wall looks as those beside it do
    moved({ground, height}) {
      const found = new Set(), had = this.earth;
      for (let n = 0; n < SIZE * SIZE; n++) if (ground[n] !== had.ground[n] || height[n] !== had.height[n]) for (const [a, b] of [[0, 0], ...AROUND]) { const on = this.worldOn(n % SIZE + a, Math.floor(n / SIZE) + b); if (on >= 0) found.add(on); }
      return found;
    }
    ground_(n, {ground, height}) {
      const worldPoint = (x, y) => this.viewPoint(x, y, (4 - this.rotation) & 3);
      const looks = (x, y) => {
        if (x < 0 || y < 0 || x >= SIZE || y >= SIZE) return 0;
        const [worldX, worldY] = worldPoint(x, y);
        return ground[worldY * SIZE + worldX];
      }, walls = this.looks.walls;
      const mask = (x, y, same) => AROUND.reduce((all, [a, b], k) => all | (same(looks(x + a, y + b)) ? 1 << k : 0), 0);
      const put = (of, m) => { const tile = of[m] || of[15] || Object.values(of)[0]; this.lay(n, tile); };
      const x = this.xs[n], y = this.ys[n], [worldX, worldY] = worldPoint(x, y), kind = looks(x, y), high = height[worldY * SIZE + worldX];
      if (kind === MOAT) put(walls.moat, mask(x, y, k => k === MOAT));
      else if (kind === PLANNED) this.logic[n] |= PLAN;
      else if (WALLS[kind]) { put(walls[WALLS[kind]], mask(x, y, k => WALLS[k])); }
      this.height[n] = high;
    }
    // The parts of a keep's entrance stand side by side along the wall they belong to; the two outer ones have another picture on the wall that runs
    // down to the right, the middle one under a camera turned by a quarter. source: the keeps of 70 saved games, their entrance on three sides
    doorway(h, its) {
      const turned = this.rotation & 1, along = its.houses.some(o => DOOR.includes(o.kind) && o.owner === h.owner && o.x === h.x && Math.abs(o.y - h.y) === 1) ? 1 : 0;
      return h.kind === DOOR[2] ? turned : along ^ turned;
    }
    // puts a building's record in its place and tells how it lies there: {lively, tiles: [[tile, what it looks like, by how much its picture differs, height or null]]}
    house(h, its) {
      const all = this.looks.houses[h.kind], v = this.houses.view, at = (h.nr - 1) * this.houses.size, B = AT.building; if (!all) return null;
      let turn = h.variation ?? this.turnOf(h, its);
      if (h.kind === BRIDGE && turn != null) turn = this.viewTurn(turn);
      else if ((this.rotation & 1) && (turn === 80 || turn === 81)) turn = turn === 80 ? 81 : 80;
      else if ((this.rotation & 2) && (turn === 0 || turn === 15)) turn = turn === 0 ? 15 : 0;
      const busy = this.staffed(h) ? 1 : 0, most = all[0][0], lies = [];
      // the sample that is most like it: turned the same way, the same ware, as many of it, at work or not
      const far = one => (one[0] === (turn ?? most) ? 0 : 1000) + (one[1] === h.ware ? 0 : h.kind === PILE ? 500 : 1) + (h.kind === PILE ? Math.abs(one[2] - h.stock) : 0) + (one[3] === busy ? 0 : 100);
      const [templateTurn, , , , record, tiles] = all.reduce((best, one) => far(one) < far(best) ? one : best);
      // Ordinary directional building sheets use a bank of width² parts for each facing. Variation 8 has its own fixed bank.
      let shift = DOOR.includes(h.kind) ? this.doorway(h, its)
        : h.kind === HOVEL ? this.number_(HOVELS[this.roundOf(h, its.book)]) - Math.min(...tiles.map(tile => this.number_(tile[2])))
        : NORTH_HOUSES.has(h.kind) && templateTurn < 8 ? (((templateTurn - 2 * this.rotation) & 7) - templateTurn) * tiles.length : 0;
      const corner = this.viewPoint(h.x, h.y), opposite = this.viewPoint(h.x + h.wide - 1, h.y + h.deep - 1);
      const x = Math.min(corner[0], opposite[0]), y = Math.min(corner[1], opposite[1]);
      let p = 0; for (const [from, many] of DRAWN) for (let i = 0; i < many; i++, p += 2) v.setUint8(at + from + i, parseInt(record.slice(p, p + 2), 16));
      v.setInt16(at + B.logicalState, 2, true); v.setInt16(at + B.buildingType, h.kind, true); v.setInt32(at + B.uid, h.uid, true); v.setInt16(at + B.x, x, true); v.setInt16(at + B.y, y, true); v.setInt32(at + B.renderColorPlayerID, h.owner, true);
      for (let k = 0; k < 16; k++) v.setInt32(at + B.tileRefs + 4 * k, this.on(x + k % 4, y + (k >> 2)), true);
      if (this.looks.work?.[h.kind]?.rows) {  // its roof is off while somebody is in it. source: updateBuildingGraphicsLayer 0x00506370
        const was = v.getInt16(at + B.buildingIsVisuallyActive, true) ? 1 : 0, off = v.getInt32(at + B.visuallyActiveSpriteID, true), open = this.working(h) && off > 1 ? 1 : 0;
        if (open !== was) shift += (open - was) * (off - v.getInt32(at + B.spriteID, true) - v.getInt32(at + B.keepSpriteVariantOffset, true));
        v.setInt16(at + B.buildingIsVisuallyActive, open, true); v.setInt16(at + B.tickRelatedVisuallyActiveIndicator, open * OPEN, true);
      }
      if (h.kind === BRIDGE) {  // no recording says whether it is raised: it is shown lowered, also where the sample of its direction was a raised one. source: UpdateDrawBridge
        const way = templateTurn >> 1 & 3; v.setUint8(at + B.drawBridgeState1, 0); v.setInt32(at + B.animationFrame, 1 + 8 * way, true); v.setInt32(at + B.displayOwnerFlag, 1, true);
        CHAINS.forEach((chain, k) => v.setInt32(at + B.extraAnimationSprite1 + 4 * k, k === way ? chain : 0, true));
      }
      const footprint = tiles.map(([dx, dy]) => this.on(x + dx, y + dy)).filter(n => n >= 0);
      const ground = common(footprint.map(n => this.base.height[n])) ?? 8;
      // Gate tiles sit above the passage, and a bridge's banks sit above its span.
      const heights = tiles.map(tile => tile[10]);
      const templateLevel = h.kind === BRIDGE ? Math.max(...heights) : common(heights);
      const platform = GATES.includes(h.kind) ? -UNDER_GATE : 0;
      if (h.health >= h.most && h.kind >= 74 && h.kind <= 78) {
        // Tower crack slots share the overlay record with doors and other intact details.
        for (const slot of [0x6c, 0x70, 0x74, 0x78, 0x7c, 0x80, 0x84, 0x88]) v.setInt32(at + slot, 0, true);
      }
      for (const tile of tiles) {
        const [a, b] = tile, n = this.on(x + a, y + b); if (n < 0) continue;
        lies.push([n, tile.slice(2), shift, its.earth ? null : Math.max(0, Math.min(255, ground + platform + tile[10] - templateLevel))]);
      }
      const flag = this.looks.waves.indexOf(v.getInt32(at + B.overlayImageID, true));
      return {lively: [h.nr, flag, busy ? this.looks.moves[h.kind] : null, this.looks.work?.[h.kind], busy ? h.staff ?? 1 : 0], tiles: lies};
    }
    // which of the looks a hovel has: how many his owner built before it, those that are gone among them
    roundOf(h, book) {
      const all = book?.houses; if (!all) return 0;
      if (this.rounds?.all !== all || this.rounds.many !== all.size) {
        const built = new Map(), of = new Map(); this.rounds = {all, many: all.size, of};
        for (const l of [...all.values()].filter(l => l.what[1] === HOVEL).sort((a, b) => a.uid - b.uid)) { const before = built.get(l.what[0]) || 0; of.set(l.uid, before % HOVELS.length); built.set(l.what[0], before + 1); }
      }
      return this.rounds.of.get(h.uid) || 0;
    }
    // which way a gate leads: where the people who went through it came out; and a drawbridge lies before its gate
    turnOf(h, its) {
      if (h.kind === BRIDGE) {
        const direction = this.connectedDirection(h, its.houses, other => GATES.includes(other.kind));
        return direction < 0 ? null : direction;
      }
      if (!GATES.includes(h.kind)) return null;
      const bridge = this.connectedDirection(h, its.houses, other => other.kind === BRIDGE);
      // The bridge meets an east-west gate (80) or a north-south one (81).
      if (bridge >= 0) return bridge % 4 ? 80 : 81;
      const known = this.gate.get(h.uid); if (known) return known;
      let along = 0; const inside = n => n % SIZE >= h.x && n % SIZE < h.x + h.wide && Math.floor(n / SIZE) >= h.y && Math.floor(n / SIZE) < h.y + h.deep;
      for (const l of its.book.units.values()) for (let i = 1; i < l.tiles.length; i++) if (inside(l.tiles[i]) && inside(l.tiles[i - 1])) along += Math.abs(l.tiles[i] % SIZE - l.tiles[i - 1] % SIZE) - Math.abs(Math.floor(l.tiles[i] / SIZE) - Math.floor(l.tiles[i - 1] / SIZE));
      if (!along) return null;
      const turn = along > 0 ? 80 : 81;  // source: updateGatePassagePathLinkage 0x00499FA0
      this.gate.set(h.uid, turn); return turn;
    }
    connectedDirection(h, houses, isOther) {
      let best = Infinity, direction = -1;
      for (const other of houses) {
        if (other.owner !== h.owner || !isOther(other)) continue;
        const wide = (h.wide + other.wide) / 2, deep = (h.deep + other.deep) / 2;
        const dx = other.x - h.x + (other.wide - h.wide) / 2;
        const dy = other.y - h.y + (other.deep - h.deep) / 2;
        if (Math.abs(dx) > wide || Math.abs(dy) > deep) continue;
        const distance = Math.hypot(dx, dy);
        if (distance && distance < best) {
          best = distance;
          direction = Math.abs(dx) > Math.abs(dy) ? turnOf(dx, 0) : turnOf(0, dy);
        }
      }
      return direction;
    }
    moveHouses(t, houses) {
      const v = this.houses.view, B = AT.building, waves = this.looks.waves;
      for (const [nr, flag, moves, work, staffed] of this.lively) {
        const at = (nr - 1) * this.houses.size;
        if (flag >= 0) v.setInt32(at + B.overlayImageID, waves[(flag + Math.floor(t / 2)) % waves.length], true);  // a new one every second tick, the same for all
        for (const [slot, [every, frames]] of Object.entries(moves || {})) v.setInt32(at + (+slot ? B.extraAnimationSprite1 + 4 * (slot - 1) : B.animationFrame), frames[Math.floor((t + nr * 7) / every) % frames.length], true);
        if (!work) continue;
        if (work.clock) { this.goRound(at, work.clock, t + nr * 7, staffed); continue; }
        const now = this.atWork.get(nr), turn = Math.floor((t + nr * 7) / WORKS), [picture, blend, beside] = now ? this.workAt(work, now, t) : [0, UNSEEN, 0];
        v.setInt16(at + B.renderAnimation, now ? 1 : 0, true); v.setInt32(at + B.animationFrame, picture, true); v.setInt16(at + B.renderBlendStrength, blend, true);
        if (work.fire) v.setInt32(at + B.extraAnimationSprite1, now ? work.fire[turn % work.fire.length] : 0, true); else if (work.rows.some(row => row[2] !== null)) v.setInt32(at + B.extraAnimationSprite1, beside, true);
        if (work.smoke) v.setInt32(at + B.extraAnimationSprite1 + 4, staffed ? work.smoke[turn % work.smoke.length] : 0, true);
      }
    }

    // the men of a quarry or an iron mine, who are pictures of the house: all there go round, too few stand, nobody is not to be seen. source: UpdateQuarry, UpdateIronMine
    goRound(at, {every, need, slots, states}, t, men) {
      const v = this.houses.view, B = AT.building, put = (place, picture) => v.setInt32(at + B.extraAnimationSprite1 + 4 * (place - 1), picture, true);
      const step = Math.floor(t / every) % slots[1].length; if (men >= need) for (const place in slots) put(place, slots[place][step]); else for (const place in slots) put(place, 0);
      if (need > 1) { if (men < need) QUARRY.forEach(([place, picture, least]) => put(place, men >= least ? picture : 0)); return; }
      const does = men < need ? 0 : states[1][step], oven = men < need ? 0 : states[2][step], heat = oven ? slots[2][step] - OVEN >> 2 : 0;
      v.setInt16(at + B.state, does, true); v.setInt16(at + B.extraAnimationState1, oven, true); v.setUint8(at + B.smelterBlendStrength, HEAT[Math.min(heat, HEAT.length - 1)]);
    }

    // Use the last falling pose in CORPSE and DISAPPEAR. Some kinds skip CORPSE and hold their pose in the fall's frame table.
    deathPose(P, u, d, state, turn, t) {
      if (!falling(state) && state !== CORPSE && state !== DISAPPEAR) return null;
      const did = u.life.did, start = phaseStart(did, d);
      let previous = start - 1;
      if (state === DISAPPEAR && stateOf(did[previous]) === CORPSE) previous = phaseStart(did, previous) - 1;
      const before = stateOf(did[previous]), wasFalling = falling(before), settled = !falling(state);
      if (state === DISAPPEAR && !wasFalling && stateOf(did[start - 1]) !== CORPSE && u.health > 0) return null;
      const look = P.states[wasFalling && settled ? before : state];
      const corpse = settled ? P.states[CORPSE] : null;
      const pose = look?.once && look.still ? look : corpse?.still ? corpse : P.states[FIRST_DEATH];
      const blend = state === DISAPPEAR ? Math.min(FADE_TICKS, t - did[start][0]) : 0;
      return {p: pose?.still ? fallPicture(pose, turn, settled ? Infinity : t - did[start][0]) : null, blend, look: pose};
    }
    // whether somebody shoots level (0), down from above (1) or up from below (2); far shots are always level. source: acquireShootTarget.cpp
    aims(whom, u, high, its, houses) {
      const other = typeof whom === 'string' && whom[0] === 'u' && (its.numbered ||= new Map(its.units.map(one => [one.nr, one]))).get(+whom.slice(1)), n = other ? this.worldOn(other.x, other.y) : -1;
      if (n < 0 || 8 * Math.max(Math.abs(other.x - u.x), Math.abs(other.y - u.y)) > LONG_SHOT) return 0;
      const more = high - this.height[n] - (other.draw?.[2] ?? this.standingOn(other, n, houses.get(this.site[n]), false, its.fighters));
      return more > ABOVE ? 1 : more < -ABOVE ? 2 : 0;
    }
    // whether he sat on the ground before he began what he does at the d-th entry
    sat(P, u, d) {
      const did = u.life.did; let s = phaseStart(did, d) - 1; while (s >= 0 && !stateOf(did[s])) s = phaseStart(did, s) - 1;
      const course = s >= 0 && P.states[stateOf(did[s])]?.course; if (!course?.rests || !did[s + 1]) return false;
      return did[s + 1][0] - this.since(u.life, s) > restOf(course, u);
    }
    // Older books have no unit height. Use the tile's walkable flag, not the height of the whole building.
    standingOn(u, n, house, moves, fighters) {
      const flags = this.logic[n];
      if (flags & STAIRS) return 12;
      if (house && GATES.includes(house.kind)) {
        return MOUNTED.has(u.kind) || moves || !fighters?.includes(u.kind) || house.owner !== u.owner ? UNDER_GATE : 40;
      }
      if (flags & BUILDING) return 2;
      if (flags & ROOF && house && !MOUNTED.has(u.kind)) return this.looks.roofs[house.kind] || 0;
      if (flags & WALL && !house) return 4;
      return 0;
    }
    people(t, its) {
      const {units, means} = its, many = units.reduce((most, u) => Math.max(most, u.nr), 0), v = this.room('units', 'unit', many), parts = this.parts = new Float32Array(2 * many), U = AT.unit, houses = new Map(its.houses.map(h => [h.nr, h]));
      for (const u of units) {
        const P = this.looks.people[u.kind], n = this.worldOn(u.x, u.y); if (!P || !P.gm || n < 0) continue;
        const l = u.life, d = Math.max(0, upTo(l.did, t, first)), did = l.did[d], state = stateOf(did);
        const faded = did ? this.faded(l, d, t) : 0; if (faded >= FADE_TICKS) continue;
        if (u.draw ? u.draw[6] : did && !faded && this.inside(l, d)) continue;
        // a new one who has shown nothing yet stands there as if he was about to walk
        const k = did ? this.drawnBy(l, d) : d, by = l.did[k], look = P.states[stateOf(by)] || (by && P.walk ? {walk: P.walk} : {}), body = by ? (means[by[1]] || u.is).body : u.is.body, until = k < d ? l.did[k + 1][0] : t;
        const where = this.place(l, t, means), moves = body === 'walks' || body === 'climbs'; let turn = where.turn;
        const aim = !moves && FIGHTS.has(body) && by && by[2] ? its.where(by[2], t) : null;
        const facing = aim && (aim[0] !== u.x || aim[1] !== u.y) ? Math.round(Math.atan2(aim[0] - u.x, u.y - aim[1]) / Math.PI * 4 + 8) % 8 : -1, apart = look.course?.apart;
        if (facing >= 0 && !apart) turn = facing;
        if (look.faces !== undefined && !moves) turn = look.faces;
        if (turn < 0) for (let k = upTo(l.ticks, t); k > 0 && turn < 0; k--) turn = turnOf(l.tiles[k] % SIZE - l.tiles[k - 1] % SIZE, Math.floor(l.tiles[k] / SIZE) - Math.floor(l.tiles[k - 1] / SIZE));
        if (turn < 0) turn = 4;
        turn = this.viewTurn(turn);
        const death = this.deathPose(P, u, d, state, turn, t);
        if (death?.blend === FADE_TICKS) continue;
        const since = !by ? l.born : look.course?.lot === 'aim' ? l.did[phaseStart(l.did, k)][0] : this.since(l, k);  // every shot begins anew
        const house = houses.get(this.site[n]), rise = u.draw?.[2] ?? this.standingOn(u, n, house, moves, its.fighters);
        const how = look.course && {aims: look.course.lot === 'aim' ? this.aims(by[2], u, this.height[n] + rise, its, houses) : 0, seats: !(this.logic[n] & (ROOF | WALL)), sat: !!look.course.up && this.sat(P, u, k)};
        let p = death?.p ?? this.picture(P, look, {u, turn, body, moves, went: where.went, since, t: until, how});
        if (u.kind === PEASANT && state === CAMPFIRE && !moves) {
          const captured = u.draw?.[7];
          // Campfire substates are absent from old books. Keep a seated or standing pose for the whole wait.
          p = captured ? captured - 1 - ((captured - 1) & 3) + ((captured - 1 + this.rotation) & 3) + 1
            : (u.nr & 1 ? 173 : 129) + (turn >> 1);  // UpdatePeasant: last pictures of sit down and stand up
        }
        if (p <= 0) continue;
        const at = (u.nr - 1) * this.units.size, h = (name, value) => v.setInt16(at + U[name], value, true), i = (name, value) => v.setInt32(at + U[name], value, true);
        const [dx, dy] = !death && where.off ? TURN[this.viewTurn(where.turn)] : [0, 0];
        if (death?.blend || faded) v.setInt8(at + U.disappearFadeAlphaCountdown, death?.blend || faded);
        // UpdateHorseArcher: the main sprite varies with the unit slot. The overlay displays the player's colour.
        const horseArcher = u.kind === HORSE_ARCHER;
        const colour = horseArcher ? u.nr & 7 : {owner: u.owner, some8: u.uid & 7, some9: u.uid % 9, none: 0}[P.colour];
        h('logicalState', 2); i('tile', n); i('uid', u.uid); h('unitType', u.kind); h('owner', u.owner); h('state', +state); i('gfxNumber', p); h('spriteID', P.gm); h('overlaySpriteID', P.over); h('graphicSize', P.size);
        i('calculatedOwnerPlayerIndex', colour); h('displayColorPlayerID', horseArcher ? u.owner : colour); h('facingDirectionMapOrientationCorrected', turn); h('spriteOriginX', P.origin[0]); h('spriteOriginY', P.origin[1]);
        const ax = 14 + (dx - dy) * 16 * where.off, ay = 8 + (dx + dy) * 8 * where.off; h('orientationRelatedPositionX', Math.round(ax)); h('orientationRelatedPositionY', Math.round(ay)); parts[2 * u.nr - 2] = ax - Math.round(ax); parts[2 * u.nr - 1] = ay - Math.round(ay);  // source: all standing ones of the saved games have 14 and 8
        const batch = u.draw?.[5] ?? 0;
        if (u.draw) {
          const [, terrain, , offset, submerged] = u.draw;
          h('terrainOrClimbHeight', terrain); h('offsetGraphicsHeight', offset);
          v.setInt8(at + U.negativeHeight, submerged);
        } else v.setUint8(at + U.loweredViewHeightOffset, this.height[n]);
        h('buildingHeight', rise);
        i('renderBatchMode', batch); if (rise <= 0 && this.underGate(l, t)) i('vanish', 1);
        const layers = death?.look ?? look;
        if (layers.over) { i('overlayImageID', p + layers.over[0]); h('overlayImageYOffset', layers.over[1]); }
        else if (layers.overlay) i('overlayImageID', stillPicture(layers.overlay, turn, until - since, layers.once));
        else if (look.course?.under) i('overlayImageID', coursePicture({lot: look.course.lot, of: look.course.under}, u, apart ? (facing < 0 ? turn : this.viewTurn(facing)) + apart & 7 : turn, until - since));
        if (layers.third) { i('imageID2', p + layers.third[0]); h('imageID2YOffset_OR_trailImageID', layers.third[1]); }
      }
    }
    // Older files distinguish ripe from growing; anchor the other stages to observed harvest transitions.
    appleStage(p, t) {
      if (p.stage !== undefined) return p.stage;
      if (p.fares === 'ripe') return 3;
      const history = p.life.fared, at = upTo(history, t, first), last = history[at - 1], next = history[at + 1];
      if (last?.[1] === 'ripe') {
        const phase = APPLE_UNRIPE.findIndex(end => t - history[at][0] < end);
        return phase < 0 ? 2 : [4, 5, 0, 1][phase];
      }
      const until = next?.[1] === 'ripe' ? next[0] - t : 1000 - (t - p.life.born);
      return until > 500 ? 0 : until > 200 ? 1 : 2;
    }
    // ---- trees
    plants(t, its) {
      const v = this.room('trees', 'tree', Math.max(0, ...its.plants.map(p => p.nr))), T = AT.tree; this.swaying = [];
      for (const p of its.plants) {
        const own = this.looks.trees[p.kind], n = this.worldOn(p.x, p.y); if (!own || n < 0) continue;
        const at = (p.nr - 1) * this.trees.size, i = (name, value) => v.setInt32(at + T[name], value, true), h = (name, value) => v.setInt16(at + T[name], value, true); let frame = 1, sways = false;
        if (p.fares === 'scenery') frame = this.planted.get(this.on(p.x, p.y)) ?? 1;
        else if (p.fares === 'falls') { const k = upTo(p.life.fared, t, first), [begins] = p.life.fared[k], ends = p.life.fared[k + 1]?.[0] ?? begins + 50; frame = Math.round(FALLS[0] + (FALLS[1] - FALLS[0]) * Math.min(1, (t - begins) / (ends - begins))); }
        else if (p.fares === 'lies') frame = LIES; else if (p.fares === 'withers') frame = WITHERED;
        else {
          const base = p.kind === APPLE ? APPLE_IMAGES[this.appleStage(p, t)] : GROWN.find(([logs]) => p.logs >= logs)?.[1];
          frame = (base ?? 75) + 1; sways = true;
        }
        i('spriteFrame', frame); h('treeGmID', own[0]); h('gmOriginX', own[1]); h('gmOriginY', own[2]); h('state', 2); i('uid', p.uid); i('tile', n); i('stage', p.logs);
        if (p.kind === APPLE) i('appleTreeColorVariation', p.palette ?? APPLE_COLOURS[p.uid & 1]);
        if (sways) this.swaying.push([at, frame - 1, (p.uid >>> 0) * 13]);
      }
    }
  }

  // A saved game goes on by itself: everybody walks the way the game has planned for him, and whoever stands goes on with what he does.
  // All the rest is the saved moment itself. Nobody gets a new order here and nothing is hit: that only the game can tell.
  class Foretold extends Acted {
    take(buffer) {
      const ready = super.take(buffer); this.began = this.tick; this.treeClock = null; this.stays.clear();
      this.saved = ['units', 'houses', 'trees'].map(name => { const v = this[name].view, its = new Uint8Array(v.buffer, v.byteOffset, v.byteLength); return [its, its.slice()]; });
      const T = AT.tree, v = this.trees.view; this.swaying = [];
      for (let n = 0; n < this.trees.many; n++) {
        const at = n * this.trees.size, kind = v.getInt16(at + T.treeType, true), frame = v.getInt32(at + T.spriteFrame, true);
        if (v.getInt16(at + T.state, true) && [1, 2, 3, 4, APPLE].includes(kind) && frame > 0 && frame <= 100) {
          const base = Math.floor((frame - 1) / 25) * 25;
          this.swaying.push([at, base, Math.max(0, this.looks.sways.indexOf(frame - base))]);
        }
      }
      return ready;
    }
    at(t, its) {
      for (const [now, then] of this.saved) now.set(then); this.parts = new Float32Array(2 * this.units.many);
      if (t > this.began) { this.people(t, its); this.moveHouses(t); }
      this.tick = t; this.treeClock = t > this.began ? t - this.began : null;
    }
    people(t, {units, means}) {
      const v = this.units.view, U = AT.unit;
      for (const u of units) {
        const at = (u.nr - 1) * this.units.size, P = this.looks.people[u.kind], l = u.life; if (!P || !P.gm || v.getInt16(at + U.isHidden, true)) continue;
        const get = name => v.getInt16(at + U[name], true), h = (name, value) => v.setInt16(at + U[name], value, true), i = (name, value) => v.setInt32(at + U[name], value, true);
        const look = P.states[get('state')] || {}, was = v.getInt32(at + U.gfxNumber, true), faced = get('facingDirectionMapOrientationCorrected') & 7; let p = was;
        if (l.ticks.length > 1) {  // on his way
          const where = this.place(l, t, means), turn = where.turn < 0 ? faced : where.turn, body = u.is.body, moves = body === 'walks' || body === 'climbs', [dx, dy] = TURN[turn], n = this.on(u.x, u.y);
          let x = 14 + (dx - dy) * 16 * where.off, y = 8 + (dx + dy) * 8 * where.off;
          if (t < l.ticks[1]) { const part = (t - l.ticks[0]) / (l.ticks[1] - l.ticks[0]); x = get('orientationRelatedPositionX') * (1 - part) + (14 + (dx - dy) * 8) * part; y = get('orientationRelatedPositionY') * (1 - part) + (8 + (dx + dy) * 4) * part; }
          h('orientationRelatedPositionX', Math.round(x)); h('orientationRelatedPositionY', Math.round(y)); this.parts[2 * u.nr - 2] = x - Math.round(x); this.parts[2 * u.nr - 1] = y - Math.round(y); h('facingDirectionMapOrientationCorrected', turn);
          const walk = (look.wares && look.wares[u.load]) || look.walk || P.walk, [many, next] = walk && LOOPS[walk[0]] || LOOPS[16], begun = walk ? (was - walk[1] - (walk[0] === 17 ? faced * 16 : faced)) / next : -1;
          p = this.picture(P, look, {u, turn, body, moves, went: where.went + (Number.isInteger(begun) && begun >= 0 && begun < many ? begun / STEPS : 0), since: t, t});
          if (u.x + SIZE * u.y !== l.tiles[0] && n >= 0) { if (this.site[n] !== this.site[v.getInt32(at + U.tile, true)]) h('buildingHeight', 0); i('tile', n); v.setUint8(at + U.loweredViewHeightOffset, this.height[n]); h('terrainOrClimbHeight', 0); }
        } else if (look.course) p = courseFrom(look.course, u, faced, was, t - this.began);
        else for (const [frames, every, from, turns, next] of look.still || P.still || []) {
          const now = frames.findIndex(frame => from + turns[faced] + frame * next === was); if (now < 0) continue;
          const step = now + Math.floor((t - this.began) / every); p = from + turns[faced] + (look.once ? frames[Math.min(frames.length - 1, step)] : frames[step % frames.length]) * next; break;
        }
        if (p <= 0 || p === was) continue;
        i('gfxNumber', p);
        for (const name of ['overlayImageID', 'imageID2']) { const other = v.getInt32(at + U[name], true); if (other > 0) i(name, other + p - was); }
      }
    }
    moveHouses(t) {
      const v = this.houses.view, B = AT.building, waves = this.looks.waves, gone = t - this.began;
      for (let n = 0; n < this.houses.many; n++) {
        const at = n * this.houses.size, flag = v.getInt32(at + B.overlayImageID, true), from = waves.indexOf(flag), moves = this.looks.moves[v.getInt16(at + B.buildingType, true)];
        if (!v.getInt16(at + B.logicalState, true)) continue;
        if (flag > 0 && from >= 0) v.setInt32(at + B.overlayImageID, waves[(from + (gone >> 1)) % waves.length], true);
        if (moves && v.getInt16(at + B.buildingIsVisuallyActive, true)) for (const [slot, [every, frames]] of Object.entries(moves)) {
          const where = at + (+slot ? B.extraAnimationSprite1 + 4 * (slot - 1) : B.animationFrame), now = frames.indexOf(v.getInt32(where, true)); if (now >= 0) v.setInt32(where, frames[(now + Math.floor(gone / every)) % frames.length], true);
        }
      }
    }
  }
  return {Replay, Foretold};
};
if (typeof module !== 'undefined') module.exports = {replaysOf};
