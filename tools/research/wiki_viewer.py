"""Picture and animation viewer of the SHC wiki (Daniel 01.12.2026 22:03: "wenn man auf ein bild klickt dieses gross gezeigt wird und man
kann das wieder schliessen oder eben im ordner oeffnen oder downloaden. Gleiches geht auch bei animationen die man auch im detail
anschauen kann oder eben exportieren kann als video oder als png sequence bzw. auch die tilemap ... erstmal eine version des spiels
angeben das muesste man halt im setting machen ... kannst du bei mir schon direkt auswaehlen"; 23:23: "warum kann ich die bilder
nicht oeffnen, warum hast du mein spiel nicht hinterlegt").

Click any picture or animation on a page: it opens large in a window (close: the x top right, Esc or a click beside it).
- picture: zoom, download, the game file it comes from with the full path in the chosen game folder, open that folder
- animation: play / pause / step, direction, zoom; downloads: picture sheet (PNG), all single frames (ZIP), video per direction (WebM)
The game folder is a setting (key -> Settings), preset to Daniel's Team-Liga install, remembered per viewer.
"Open folder": a web page cannot start the Explorer by itself; the button copies the Explorer command to paste into Win+R,
until a link handler is set up (asked 01.12.2026).
"""

import io
import json
import os

DEFAULT_GAME = "C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Extreme Team-Liga"  # source: Daniel 23:23 "mein spiel"

CSS = (
    "#vw{position:fixed;inset:0;z-index:20;background:#000a;display:none;align-items:center;justify-content:center}"
    "#vw.open{display:flex}#vwbox{position:relative;background:#f4ead2;color:#2b1a0c;border:3px ridge #8a6a3a;border-radius:6px;"
    "padding:12px 16px;max-width:calc(100vw - 32px);max-height:calc(100vh - 32px);overflow:auto;font-size:13px;box-sizing:border-box}"
    "#vwx{position:absolute;right:8px;top:4px;cursor:pointer;font-weight:bold;font-size:16px}"
    "#vwstage{display:flex;justify-content:center;align-items:flex-end;min-height:120px;margin:8px 0;background:"
    "repeating-conic-gradient(#ddd 0 25%,#fff 0 50%) 0 0/16px 16px;overflow:auto;max-height:60vh}"
    "#vwstage img,#vwstage div{image-rendering:pixelated}#vwbar{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:6px 0}"
    "#vwbar button,#vwbar a,#vwbar select{font-size:12px}#vwbar a{border:1px solid #8a6a3a;border-radius:3px;padding:2px 6px;"
    "background:#fff;color:#0645ad;text-decoration:none}#vwbar a:hover,#vwbar button:hover{filter:brightness(0.92)}"
    "#vwsrc{font-family:Consolas,monospace;font-size:12px;word-break:break-all}"
    ".wm img,.wm .anim{cursor:zoom-in}"
)


def html():
    return (
        "<div id='vw' role='dialog' aria-modal='true'><div id='vwbox'><div id='vwx' title='Close (Esc)'>&#10005;</div>"
        "<b id='vwtitle'></b><div id='vwstage'></div><div id='vwbar'></div><div id='vwfile'></div></div></div>"
    )


JS = r"""<script>
(function () {
  var EXPORTS = __EXPORTS__, DEFAULT_GAME = '__DEFAULT_GAME__';
  var vw = document.getElementById('vw'), stage = document.getElementById('vwstage'), bar = document.getElementById('vwbar');
  var title = document.getElementById('vwtitle'), file = document.getElementById('vwfile'), timer = null;
  function de() { return document.body.classList.contains('lang-de'); }
  function t(en, g) { return de() ? g : en; }
  function gameDir() {
    var v = ''; try { v = localStorage.getItem('shcWikiGame') || ''; } catch (e) { v = ''; }
    return v || DEFAULT_GAME;
  }
  // the settings row: game folder, preset to Daniel's install, remembered per viewer
  var gi = document.getElementById('gamedir');
  if (gi) {
    gi.value = gameDir();
    gi.onchange = function () { try { localStorage.setItem('shcWikiGame', gi.value.trim()); } catch (e) { /* works without */ } };
  }
  function btn(label, fn) { var b = document.createElement('button'); b.type = 'button'; b.textContent = label; b.onclick = fn; bar.appendChild(b); return b; }
  // downloads and "open folder" work when the wiki comes from its own server (tools/research/wiki_server.py, http://127.0.0.1:8771);
  // Chrome blocks both on a page opened straight from the disk (tested 01.12.2026 23:33) - there the window says how to open it
  var SERVED = location.protocol === 'http:' || location.protocol === 'https:';
  var SERVER_URL = 'http://127.0.0.1:8771/Worker_Knowledge.html';
  function setHref(a, href) { a.href = href; a.setAttribute('download', ''); }
  function serverHint() {
    if (SERVED) return;
    var h = document.createElement('p');
    h.innerHTML = t('Download and "open folder" only work when the wiki runs on its server: ', 'Herunterladen und „Im Ordner öffnen“ gehen nur, wenn das Wiki über seinen Server läuft: ') +
      '<a href="' + SERVER_URL + '">' + SERVER_URL + '</a>';
    file.appendChild(h);
  }
  function link(label, href) { var a = document.createElement('a'); setHref(a, href); a.textContent = label; bar.appendChild(a); return a; }
  // the game file a picture comes from: the source line next to it (figure caption, or "Stored in the game" of a state card)
  function gameFile(el) {
    var fig = el.closest('figure'), txt = '';
    if (fig && fig.querySelector('.src')) txt = fig.querySelector('.src').textContent;
    if (!txt) { var st = el.closest('.st'); if (st && st.querySelector('.where b')) txt = st.querySelector('.where b').textContent; }
    var m = /((?:gm|gfx|fx|binks)\/[^\s,;]+)(?:\s*#(\d+))?/.exec(txt || '');
    return m ? { path: m[1], pic: m[2] } : null;
  }
  function fileBlock(el) {
    file.innerHTML = '';
    var f = gameFile(el);
    if (!f) { serverHint(); return; }
    var full = (gameDir() + '/' + f.path).replace(/\//g, '\\');
    var p = document.createElement('div');
    p.innerHTML = '<b>' + t('Game file', 'Spieldatei') + ':</b> <span id="vwsrc"></span>' + (f.pic ? ' &middot; ' + t('picture', 'Bild') + ' ' + f.pic : '');
    p.querySelector('#vwsrc').textContent = full;
    file.appendChild(p);
    // one click: the wiki's server opens the Explorer at the file (Daniel 23:29 "den ordner oeffnen lassen das waere ein klick weniger")
    if (SERVED) {
      var o = document.createElement('button'); o.type = 'button';
      o.textContent = t('Open folder', 'Im Ordner öffnen');
      o.onclick = function () {
        fetch('/__open?path=' + encodeURIComponent(full), { headers: { 'X-SHC-Wiki': '1' } }).then(function (r) {
          o.textContent = r.ok ? t('Opened in the Explorer', 'Im Explorer geöffnet') : t('Refused - file not found in the game folder', 'Abgelehnt - Datei nicht im Spielordner gefunden');
        }, function () { o.textContent = t('Server not reachable', 'Server nicht erreichbar'); });
      };
      file.appendChild(o);
    }
    // fallback without the server: copy the Explorer command for Win+R
    var b = document.createElement('button'); b.type = 'button';
    b.textContent = t('Copy Explorer command', 'Explorer-Befehl kopieren');
    b.onclick = function () {
      var cmd = 'explorer /select,"' + full + '"';
      var done = function () { b.textContent = t('Copied - paste into Win+R and press Enter', 'Kopiert - in Win+R einfügen und Enter'); };
      if (navigator.clipboard) navigator.clipboard.writeText(cmd).then(done, function () { window.prompt('Win+R:', cmd); });
      else window.prompt('Win+R:', cmd);
    };
    file.appendChild(b);
    serverHint();
  }
  function close() { vw.classList.remove('open'); clearInterval(timer); timer = null; stage.innerHTML = ''; }
  document.getElementById('vwx').onclick = close;
  vw.addEventListener('click', function (e) { if (e.target === vw) close(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && vw.classList.contains('open')) close(); });
  function openImg(img) {
    bar.innerHTML = ''; stage.innerHTML = '';
    var z = img.naturalWidth < 200 ? 3 : 1;
    var big = document.createElement('img'); big.src = img.src; stage.appendChild(big);
    function size() { big.style.width = (img.naturalWidth * z) + 'px'; }
    size();
    title.textContent = img.alt || '';
    btn('−', function () { z = Math.max(1, z - 1); size(); });
    btn('+', function () { z = Math.min(8, z + 1); size(); });
    link(t('Download picture (PNG)', 'Bild herunterladen (PNG)'), img.getAttribute('src'));
    fileBlock(img);
    vw.classList.add('open');
  }
  function openAnim(a) {
    bar.innerHTML = ''; stage.innerHTML = '';
    var cw = +a.dataset.cw, ch = +a.dataset.ch, facings = +a.dataset.facings || 1, seq = [].concat.apply([], JSON.parse(a.dataset.seqs));
    var url = a.style.backgroundImage.slice(5, -2), z = 3, dir = 0, i = 0, playing = true;
    var ds = document.getElementById('dir'); if (ds && facings > 1) dir = Math.floor((+ds.value || 0) * facings / 8); // 4-row strips: the game uses facing / 2
    var d = document.createElement('div'); stage.appendChild(d);
    var info = document.createElement('span');
    function draw() {
      d.style.width = cw * z + 'px'; d.style.height = ch * z + 'px';
      d.style.backgroundImage = 'url(' + url + ')';
      d.style.backgroundSize = 'auto ' + (ch * z * facings) + 'px';
      d.style.backgroundPosition = (-seq[i] * cw * z) + 'px ' + (-dir * ch * z) + 'px';
      info.textContent = t('frame ', 'Bild ') + (i + 1) + ' / ' + seq.length;
    }
    function tick() { if (playing) { i = (i + 1) % seq.length; draw(); } }
    function speed() {
      var tps = +((document.getElementById('tps') || {}).value || 20), step = +a.dataset.tps || 1;
      clearInterval(timer); timer = setInterval(tick, 1000 * step / Math.max(1, tps));
    }
    var key = a.dataset.exp || '';
    title.textContent = (a.closest('.st') && a.closest('.st').querySelector('.sthead')) ? a.closest('.st').querySelector('.sthead').textContent : '';
    var pb = btn('⏸', function () { playing = !playing; pb.textContent = playing ? '⏸' : '▶'; });
    btn('◀', function () { playing = false; pb.textContent = '▶'; i = (i - 1 + seq.length) % seq.length; draw(); });
    btn('▶|', function () { playing = false; pb.textContent = '▶'; i = (i + 1) % seq.length; draw(); });
    bar.appendChild(info);
    if (facings > 1) {
      var sel = document.createElement('select');
      for (var k = 0; k < facings; k += 1) { var o = document.createElement('option'); o.value = k; o.textContent = t('direction ', 'Richtung ') + k; sel.appendChild(o); }
      sel.value = dir; sel.onchange = function () { dir = +sel.value; draw(); vids(); }; bar.appendChild(sel);
    }
    btn('−', function () { z = Math.max(1, z - 1); draw(); });
    btn('+', function () { z = Math.min(8, z + 1); draw(); });
    link(t('Picture sheet (PNG)', 'Bildbogen (PNG)'), url);
    var ex = EXPORTS[key];
    var vlink = null;
    function vids() {
      if (!ex) return;
      if (!vlink) vlink = link('', '');
      var v = ex.videos[Math.min(dir, ex.videos.length - 1)];
      setHref(vlink, v); vlink.textContent = t('Video (WebM), direction ', 'Video (WebM), Richtung ') + Math.min(dir, ex.videos.length - 1);
    }
    if (ex) { link(t('All single frames (ZIP)', 'Alle Einzelbilder (ZIP)'), ex.frames_zip); vids(); }
    draw(); speed();
    fileBlock(a);
    vw.classList.add('open');
  }
  document.addEventListener('click', function (e) {
    if (e.target.closest('#vw') || e.target.closest('#top') || e.target.closest('#pops')) return;
    var a = e.target.closest('.anim');
    if (a && a.closest('.wm, section')) { e.preventDefault(); openAnim(a); return; }
    var img = e.target.closest('img');
    if (img && img.closest('.wm, section') && !img.closest('a')) { e.preventDefault(); openImg(img); }
  });
})();
</script>"""


def viewer():
    """(css, html, js) of the viewer for the page builder."""
    p = os.path.join("docs", "research", "shc_wiki", "exports", "exports.json")
    exports = json.load(io.open(p, encoding="utf-8")) if os.path.exists(p) else {}
    js = JS.replace("__EXPORTS__", json.dumps(exports)).replace("__DEFAULT_GAME__", DEFAULT_GAME)
    return CSS, html(), js
