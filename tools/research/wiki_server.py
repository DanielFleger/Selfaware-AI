"""Local server of the SHC wiki (Daniel 01.12.2026 23:34: "Ja, Server-Weg bauen"). Chrome blocks downloads and external links on pages
opened straight from the disk (tested 23:33: the shcwiki: link reached Windows, Daniel's clicks never did), so the wiki is served from
this computer instead: downloads are ordinary downloads, and "open folder" is a request to this server, which opens the Explorer.

- serves only docs/research of this repo, only on 127.0.0.1 (no other computer can reach it)
- GET /__open?path=<file>: opens the Explorer with that file selected - only for an existing file inside the Steam games folder or
  docs/research, and only when the request carries the header X-SHC-Wiki (a request from another web site cannot set it without the
  browser asking this server first, and this server never agrees) - every call is logged in wiki_server.log next to this script
- GET /__stop (same header): stops the server
- a second start while it runs just exits

Start: pythonw tools/research/wiki_server.py   then open http://127.0.0.1:8771/Worker_Knowledge.html
"""

import functools
import http.server
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "docs", "research"))
HOST = (
    "127.0.0.1"  # source: this computer only (Daniel 23:34 "Server-Weg", the wiki is for this PC)
)
PORT = 8771  # source: ~/.claude/launch.json entry shc-wiki (01.12.2026), 8765 is taken by the other wiki
ALLOWED = [
    # source: where the wiki's game files and pictures live (Steam library of this PC, the wiki folder of this repo)
    os.path.normcase(os.path.abspath(r"C:\Program Files (x86)\Steam\steamapps\common")),
    os.path.normcase(ROOT),
]
LOG = os.path.join(HERE, "wiki_server.log")


def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))


def allowed_file(path):
    """The path if it is an existing file inside an allowed folder, else None (and the reason is logged)."""
    p = os.path.abspath(path)
    n = os.path.normcase(p)
    if not any(n == a or n.startswith(a + os.sep) for a in ALLOWED):
        log("REFUSED outside the allowed folders: %r" % p)
        return None
    if not os.path.isfile(p):
        log("REFUSED not an existing file: %r" % p)
        return None
    return p


def raise_window(proc, folder):
    sys.path.insert(0, HERE)
    from wiki_front import front_for

    try:
        log("FRONT %s %s" % (folder, front_for(proc, folder)))
    except Exception as e:  # the window stays where Windows put it; the reason is in the log
        log("FRONT failed: %r" % e)


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):  # quiet: only the own log
        pass

    def reply(self, code, text):
        body = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path in ("/__open", "/__stop"):
            if self.headers.get("X-SHC-Wiki") != "1":
                log("REFUSED %s without the wiki header" % u.path)
                return self.reply(403, "refused")
            if u.path == "/__stop":
                log("STOP")
                self.reply(200, "stopping")
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return None
            q = urllib.parse.parse_qs(u.query)
            p = allowed_file((q.get("path") or [""])[0])
            if not p:
                return self.reply(404, "refused")
            log("OPEN %s" % p)
            # one command line string: as a list, Python quotes the whole '/select,<path with spaces>' and the Explorer then
            # ignores it and opens 'Dokumente' (seen 01.12.2026 23:35)
            proc = subprocess.Popen('explorer.exe /select,"%s"' % p)
            # the server runs in the background, so Windows would leave the new window behind the browser (Daniel 23:42 "oeffnet
            # das fenster hinten") - raise it once it is ready (tools/research/wiki_front.py), in its own thread
            threading.Thread(
                target=raise_window, args=(proc, os.path.dirname(p)), daemon=True
            ).start()
            return self.reply(200, "opened")
        return super().do_GET()


def main():
    with socket.socket() as s:
        if s.connect_ex((HOST, PORT)) == 0:
            print("already running on %s:%d" % (HOST, PORT))
            return 0
    srv = http.server.ThreadingHTTPServer((HOST, PORT), functools.partial(Handler, directory=ROOT))
    log("START %s:%d serving %s" % (HOST, PORT, ROOT))
    srv.serve_forever()
    log("STOPPED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
