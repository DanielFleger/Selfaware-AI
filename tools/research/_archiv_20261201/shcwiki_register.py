"""Registers (or removes) the link type shcwiki: for the current Windows user only (HKCU - no admin rights, nothing system-wide),
so the SHC wiki's "open folder" button opens the Explorer at a game file (Daniel 01.12.2026 23:29: "du kannst auch gerne den ordner
oeffnen lassen"). The link is handled by tools/research/shcwiki_open.py with pythonw (no console window).

Call: python tools/research/shcwiki_register.py          -> register
      python tools/research/shcwiki_register.py remove   -> remove again (the way back)
"""

import os
import sys
import winreg

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = r"Software\Classes\shcwiki"


def pythonw():
    p = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(p):
        raise SystemExit("pythonw.exe not found next to %s" % sys.executable)
    return p


def register():
    cmd = '"%s" "%s" "%%1"' % (pythonw(), os.path.join(HERE, "shcwiki_open.py"))
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "URL:SHC wiki open folder")
        winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY + r"\shell\open\command") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)
    print("registered:", cmd)


def remove():
    for sub in (r"\shell\open\command", r"\shell\open", r"\shell", ""):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEY + sub)
        except FileNotFoundError:
            pass
    print("removed", KEY)


if __name__ == "__main__":
    remove() if sys.argv[1:] == ["remove"] else register()
