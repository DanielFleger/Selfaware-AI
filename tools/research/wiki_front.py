"""Brings an Explorer window to the front (Daniel 01.12.2026 23:42: "das open in explorer oeffnet das fenster hinten und nicht wie normal
vorne ... bitte fixen"). The wiki server runs in the background, and Windows does not let a background program put a window in front
(SetForegroundWindow only works for the program the user used last). The usual way around it: a short Alt key press first - after
that Windows accepts the foreground change - then restore and raise the window.

front_for(process, folder): waits until the new Explorer process is ready for input (WaitForInputIdle, no fixed time), takes its
window, or else the Explorer window whose title is the folder name, and brings it to the front.
"""

import ctypes
import os
import time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
VK_MENU = 0x12  # source: Windows virtual-key code of Alt (WinUser.h VK_MENU)
KEYEVENTF_KEYUP = 0x0002  # source: WinUser.h KEYEVENTF_KEYUP
SW_RESTORE = 9  # source: WinUser.h SW_RESTORE
INFINITE = 0xFFFFFFFF  # source: WinBase.h INFINITE (WaitForInputIdle waits until the process is ready, no guessed time)
GIVE_UP_S = 5  # time: every Explorer window of the 23:40/23:44 tests stood in the log within the same second as its request; 5 s is the outer bound before giving up (the delay of each look is logged, so the bound can be checked)
LOOK_EVERY_S = 0.05  # time: a look costs one window enumeration (measured: instant in the 23:44 test); 50 ms keeps the window from staying behind visibly


def explorer_windows():
    """(hwnd, pid, title) of every visible Explorer folder window (window class CabinetWClass)."""
    out = []

    def cb(hwnd, _):
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls, 64)
        if cls.value == "CabinetWClass" and user32.IsWindowVisible(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            n = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            out.append((hwnd, pid.value, buf.value))
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return out


def bring_front(hwnd):
    """Alt press + restore + foreground + top; returns True when the window is in front afterwards."""
    user32.keybd_event(VK_MENU, 0, 0, 0)
    user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
    user32.ShowWindow(hwnd, SW_RESTORE)
    user32.SetForegroundWindow(hwnd)
    user32.BringWindowToTop(hwnd)
    return user32.GetForegroundWindow() == hwnd


def front_for(proc, folder):
    """After 'explorer.exe /select,...' was started as proc: find its window (by process, else by folder name) and raise it."""
    user32.WaitForInputIdle(wintypes.HANDLE(int(proc._handle)), INFINITE)
    # the window can appear a moment after the process is idle (01.12.2026 23:44:01: not there yet -> stayed behind), so look again
    # until it is there; every look is logged with its delay by the caller
    start = time.monotonic()
    while True:
        wins = explorer_windows()
        mine = [w for w in wins if w[1] == proc.pid] or [
            w for w in wins if w[2].startswith(os.path.basename(folder))
        ]
        if mine:
            return bring_front(mine[0][0]), round(time.monotonic() - start, 2)
        if time.monotonic() - start > GIVE_UP_S:
            return None, round(time.monotonic() - start, 2)
        time.sleep(LOOK_EVERY_S)
