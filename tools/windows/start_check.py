"""Watch a game start and report every error myself (Daniel 21.12.2026: "es würde sehr helfen wenn du die error meldungen selbst
liest un isansiehst danke").

    py -3 tools/windows/start_check.py [seconds]      instance from SHC_INSTANZ (default vanilla)

Prints, as soon as they appear: ERR/FATAL lines of ucp3-error-log.log and ucp3.log, every window of the game process whose
title is not the game's own (error boxes like "FATAL" or "Error"), and whether the bridge reports "villagestudio aktiv".
Exit 0 = bridge active and no error, 1 = an error was seen, 2 = time ran out without either.
"""

import io
import json
import os
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INSTANCES = os.path.join(os.path.dirname(REPO), "VillageStudio", "lib", "instanzen.json")
WAIT = 90  # time: UCP3 needed 26 s to its config check on the first vanilla start (ucp3.log 21.12.2026), so 90 s is room
STABLE = 20  # time: the clean 1.41 crashed about 1 s after "villagestudio aktiv" (21.12.2026 22:00:44), 20 s covers that
PS_LIMIT = 30  # time: one window listing by PowerShell took under 5 s in tests; 30 s only guards against a hang

PS = (
    "Add-Type 'using System;using System.Text;using System.Runtime.InteropServices;public class W{"
    "public delegate bool P(IntPtr h,IntPtr l);[DllImport(\"user32.dll\")]public static extern bool EnumWindows(P p,IntPtr l);"
    "[DllImport(\"user32.dll\")]public static extern int GetWindowText(IntPtr h,StringBuilder s,int n);"
    "[DllImport(\"user32.dll\")]public static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);"
    "[DllImport(\"user32.dll\")]public static extern bool IsWindowVisible(IntPtr h);}';"
    "$ids=@(Get-Process 'Stronghold Crusader' -ErrorAction SilentlyContinue | % Id);"
    "[W]::EnumWindows({param($h,$l) $p=0;[void][W]::GetWindowThreadProcessId($h,[ref]$p);"
    "if($ids -contains $p -and [W]::IsWindowVisible($h)){$s=New-Object Text.StringBuilder 256;[void][W]::GetWindowText($h,$s,256);"
    "Write-Output ('{0}|{1}' -f $p,$s.ToString())};$true},[IntPtr]::Zero) | Out-Null"
)


def folder():
    want = os.environ.get("SHC_INSTANZ", "vanilla")
    lst = json.load(io.open(INSTANCES, encoding="utf-8"))
    for e in lst["instanzen"]:
        if want in (e["name"], str(e["nummer"])):
            return os.path.join(lst["stamm"], e["ordner"])
    sys.exit("instance %r not in %s" % (want, INSTANCES))


def windows():
    """Titles of all visible windows of 'Stronghold Crusader' processes (an error box is its own window with its own title)."""
    run = subprocess.run(["powershell", "-NoProfile", "-Command", PS], capture_output=True, text=True, timeout=PS_LIMIT)
    return [line.strip() for line in run.stdout.splitlines() if "|" in line]


def alive():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Stronghold Crusader.exe"], capture_output=True, text=True).stdout
    return "Stronghold Crusader.exe" in out


def crashes(since):
    """Windows 'Application Error' entries (event 1000) of the game since the given time."""
    ps = ("Get-WinEvent -FilterHashtable @{LogName='Application'; Id=1000; StartTime=(Get-Date).AddSeconds(-%d)} "
          "-ErrorAction SilentlyContinue | Where-Object { $_.Message -match 'Stronghold' } | "
          "ForEach-Object { ($_.Message -split [char]10)[0..4] -join ' | ' }" % int(time.time() - since + 5))
    run = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=PS_LIMIT)
    return [line.strip() for line in run.stdout.splitlines() if line.strip()]


def stable(started):
    """After the bridge reports active, the game must stay alive for STABLE seconds; a crash is read from the event log."""
    end = time.time() + STABLE
    while time.time() < end:
        if not alive():
            for c in crashes(started):
                print("CRASH: " + c)
            print("CRASH: the game ended within %d s after the bridge was active" % STABLE)
            return 1
        time.sleep(2)  # time: look every 2 s
    print("OK: villagestudio aktiv, no error, game still running after %d s" % STABLE)
    return 0


def main(argv):
    wait = int(argv[0]) if argv else WAIT
    base = folder()
    seen, errors, active = set(), 0, False
    started = time.time()
    end = started + wait
    while time.time() < end:
        for name in ("ucp3-error-log.log", "ucp3.log"):
            p = os.path.join(base, name)
            # only a log written after this check began: UCP rewrites both at every start, older lines are the last start's
            if os.path.exists(p) and os.path.getmtime(p) >= started - 1:
                for line in io.open(p, encoding="utf-8", errors="replace"):
                    if ("ERR|" in line or "FATAL" in line) and line not in seen:
                        seen.add(line)
                        errors += 1
                        print("ERROR in %s: %s" % (name, line.strip()))
                    if "villagestudio aktiv" in line:
                        active = True
        for w in windows():
            pid, title = w.split("|", 1)
            if title not in ("", "Stronghold Crusader") and w not in seen:
                seen.add(w)
                errors += 1
                print("WINDOW: process %s shows '%s'" % (pid, title))
        if errors:
            return 1
        if active:
            return stable(started)
        time.sleep(2)  # time: look every 2 s
    print("no error and no 'villagestudio aktiv' within %d s" % wait)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
