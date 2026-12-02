"""Opens the Explorer at a game file, or saves a wiki file into the Downloads folder, for the SHC wiki (Daniel 01.12.2026 23:29: "du
kannst auch gerne den ordner oeffnen lassen das waere ein klick weniger"; 23:30: "download picture downloaded noch nicht es oeffnet das
bild nur im neuen fenster"). A page opened from the disk can neither start the Explorer nor download a file in Chrome (the download
attribute is ignored for file: pages), so the wiki's buttons call links that Windows hands to this script (registered for Daniel's
account only by tools/research/shcwiki_register.py, HKCU\\Software\\Classes\\shcwiki):
    shcwiki:open?path=<file>   -> Explorer opens with the file selected
    shcwiki:save?path=<file>   -> the file is copied to the Downloads folder (a free name), the Explorer shows it there

Safety: only explorer.exe /select is started, only for a path that exists and lies inside an allowed folder (the Steam games folder
and this repo's docs/research); saving only copies such a file into the Downloads folder, never overwrites. Everything is logged
next to this script. With the environment variable SHCWIKI_DRY set to "yes" it only logs what it would do (for tests).

Called by Windows as: pythonw shcwiki_open.py "shcwiki:open?path=C%3A%5C..."
"""

import os
import shutil
import subprocess
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ALLOWED = [
    # source: where the wiki's game files and pictures live (Steam library of this PC, the wiki folder of this repo)
    os.path.normcase(os.path.abspath(r"C:\Program Files (x86)\Steam\steamapps\common")),
    os.path.normcase(os.path.abspath(os.path.join(HERE, "..", "..", "docs", "research"))),
]
LOG = os.path.join(HERE, "shcwiki_open.log")


def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))


def downloads():
    return os.environ.get("SHCWIKI_DEST") or os.path.join(os.path.expanduser("~"), "Downloads")


def free_name(folder, name):
    base, ext = os.path.splitext(name)
    target = os.path.join(folder, name)
    n = 1
    while os.path.exists(target):
        n += 1
        target = os.path.join(folder, "%s (%d)%s" % (base, n, ext))
    return target


def main(url):
    dry = os.environ.get("SHCWIKI_DRY") == "yes"
    parts = urllib.parse.urlparse(url)
    action = parts.path.strip("/")
    q = urllib.parse.parse_qs(parts.query)
    if parts.scheme != "shcwiki" or action not in ("open", "save") or not q.get("path"):
        log("REFUSED not a shcwiki open/save link: %r" % url)
        return 2
    path = os.path.abspath(q["path"][0])
    norm = os.path.normcase(path)
    if not any(norm == a or norm.startswith(a + os.sep) for a in ALLOWED):
        log("REFUSED outside the allowed folders: %r" % path)
        return 3
    if not os.path.exists(path):
        log("REFUSED does not exist: %r" % path)
        return 4
    if action == "save":
        if not os.path.isfile(path):
            log("REFUSED not a file: %r" % path)
            return 5
        target = free_name(downloads(), os.path.basename(path))
        log("%sSAVE %s -> %s" % ("DRY " if dry else "", path, target))
        if dry:
            return 0
        shutil.copyfile(path, target)
        path = target
    else:
        log("%sOPEN %s" % ("DRY " if dry else "", path))
        if dry:
            return 0
    subprocess.Popen(["explorer.exe", "/select," + path])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
