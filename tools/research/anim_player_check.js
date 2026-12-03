// Check of every animation player on docs/research/Worker_Knowledge.html (Daniel 03.12.2026 17:49: "chopping block agm1 spielt nicht
// ab bitte beie allen animationen nochmal checken"). Paste into the page's console (or a browser tool's JavaScript runner).
// Part 1 (always, needs no visible tab): every player has a strip, every strip loads, the strip is wide enough for the highest picture
//   index of its sequence, every multi-picture player has ticks per step, and how long each one holds one picture by its own table at
//   the page's start speed - a player that holds longer than you watch looks "stuck" although it plays right.
// Part 2 (only when the tab is visible): counts requestAnimationFrame calls first - fewer than 10 per second means the tab is hidden
//   and the playback test would be broken, so it is skipped and said so; else it opens every <details> and samples each player's
//   background-position; broken = its own table says it must have changed in the window and it did not.
// Returns a JSON summary; the page is changed only by the open details (part 2), the speed box is left as it was.
(async function () {
  const WINDOW_MS = 6000; // time: how long each player is watched in part 2
  const STEP_MS = 100; // time: sampling interval in part 2
  const LONG_S = 4; // time: report holds longer than this many seconds
  const box = document.getElementById('tps');
  const speed = +box.value || 20;
  const players = [...document.querySelectorAll('.anim')].map((el) => {
    const seq = [].concat(...JSON.parse(el.getAttribute('data-seqs')));
    const tps = +el.getAttribute('data-tps');
    let run = 1, best = 1;
    for (let i = 1; i < seq.length * 2; i++) { if (seq[i % seq.length] === seq[(i - 1) % seq.length]) { run++; best = Math.max(best, run); } else run = 1; }
    const sec = el.closest('[id$="-building"], [id^="w-"], section');
    return { el, seq, tps, distinct: new Set(seq).size, holdS: Math.min(best, seq.length) * tps / speed, where: (sec && sec.id) || '?',
      bg: (getComputedStyle(el).backgroundImage.match(/url\("?(.*?)"?\)/) || [])[1] };
  });
  const urls = [...new Set(players.map((p) => p.bg).filter(Boolean))];
  const loads = await Promise.all(urls.map((u) => new Promise((ok) => {
    const i = new Image(); i.onload = () => ok([u, i.naturalWidth]); i.onerror = () => ok([u, 0]); i.src = u; })));
  const width = Object.fromEntries(loads);
  const multi = players.filter((p) => p.distinct > 1);
  const out = {
    start_speed_ticks_per_s: speed, players: players.length, without_strip: players.filter((p) => !p.bg).length, strips: urls.length,
    broken_strips: loads.filter((l) => !l[1]).map((l) => l[0]), multi_picture: multi.length,
    multi_without_ticks: multi.filter((p) => !(p.tps > 0)).map((p) => p.where),
    strip_too_narrow: players.filter((p) => width[p.bg] && (Math.max(...p.seq) + 1) * +p.el.getAttribute('data-cw') > width[p.bg] + 0.5).map((p) => p.where),
    holds_longer_than_s: LONG_S, long_holds: multi.filter((p) => p.holdS > LONG_S).map((p) => [p.where, +p.holdS.toFixed(1)]),
  };
  let raf = 0;
  const t0 = performance.now();
  await new Promise((done) => { (function tick() { raf++; if (performance.now() - t0 < 1000) requestAnimationFrame(tick); else done(); })(); });
  out.raf_per_s = raf;
  if (raf < 10) {
    out.playback = 'not measured: only ' + raf + ' animation frames in 1 s, the tab is not visible';
    return JSON.stringify(out);
  }
  document.querySelectorAll('details').forEach((d) => { d.open = true; });
  players.forEach((p) => { p.seen = new Set([p.el.style.backgroundPosition]); });
  for (let t = 0; t < WINDOW_MS; t += STEP_MS) {
    await new Promise((r) => setTimeout(r, STEP_MS));
    players.forEach((p) => p.seen.add(p.el.style.backgroundPosition));
  }
  const mustMove = multi.filter((p) => p.tps > 0 && p.holdS * 1000 < WINDOW_MS - 1000);
  out.playback = { must_move: mustMove.length, moved: mustMove.filter((p) => p.seen.size > 1).length,
    stuck: mustMove.filter((p) => p.seen.size < 2).map((p) => [p.where, p.seq.length, p.tps]) };
  return JSON.stringify(out);
})();
