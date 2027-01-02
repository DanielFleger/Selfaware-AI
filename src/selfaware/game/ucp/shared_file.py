"""Files that the running game writes, opened for reading without standing in its way."""

import ctypes
import io
import os
import sys
import time
from ctypes import wintypes

GENERIC_READ = 0x80000000  # source: WinNT.h GENERIC_READ
SHARE_ALL = (
    0x1 | 0x2 | 0x4
)  # source: WinNT.h FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE
OPEN_EXISTING = 3  # source: fileapi.h OPEN_EXISTING
FILE_NOTIFY_REPLY = 0x01 | 0x08 | 0x10  # source: WinNT.h FILE_NAME | SIZE | LAST_WRITE
CREATE_WAITABLE_TIMER_HIGH_RESOLUTION = 0x00000002  # source: synchapi.h
TIMER_ALL_ACCESS = 0x1F0003  # source: WinNT.h
WAIT_INFINITE = 0xFFFFFFFF  # source: WinBase.h INFINITE
BAD_HANDLE = ctypes.c_void_p(-1).value  # source: WinBase.h INVALID_HANDLE_VALUE
HUNDRED_NS_PER_SECOND = 10_000_000
_kernel = []  # kernel32 with CreateFileW declared, made at the first use


def kernel():
    if not _kernel:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        ]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.FindFirstChangeNotificationW.restype = wintypes.HANDLE
        k32.FindFirstChangeNotificationW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.BOOL,
            wintypes.DWORD,
        ]
        k32.FindNextChangeNotification.argtypes = [wintypes.HANDLE]
        k32.FindCloseChangeNotification.argtypes = [wintypes.HANDLE]
        k32.WaitForMultipleObjects.restype = wintypes.DWORD
        k32.WaitForMultipleObjects.argtypes = [
            wintypes.DWORD,
            ctypes.POINTER(wintypes.HANDLE),
            wintypes.BOOL,
            wintypes.DWORD,
        ]
        k32.CreateWaitableTimerExW.restype = wintypes.HANDLE
        k32.CreateWaitableTimerExW.argtypes = [
            ctypes.c_void_p,
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
        ]
        k32.SetWaitableTimer.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(ctypes.c_int64),
            wintypes.LONG,
            ctypes.c_void_p,
            ctypes.c_void_p,
            wintypes.BOOL,
        ]
        _kernel.append(k32)
    return _kernel[0]


def open_shared(path):
    """Open a file for reading without locking it against its writer.

    Python's own open() does not let another program remove or rename the file while it is open. Until 30.12.2026 the eye
    swapped its file in by exactly that (remove the old one, rename the side file), so a reader that held eye.json at that moment made the
    swap fail: the side file stayed, and in a menu - where the eye is not called again - that view was lost. Measured on
    the laptop on 23.12.2026: in the game at 19:29:36 with SamurAI's starter attached, and outside the game with the real
    eye.lua (DD-Berichte/SAI/belege/2026-12-23_shc-befehle/auge_tausch_mit_leser.txt). Opened with FILE_SHARE_DELETE, the
    file can be swapped while this handle is open; the handle then still reads the file from before the swap."""
    if sys.platform != "win32":
        return io.open(path, "rb")
    import msvcrt

    k32 = kernel()
    handle = k32.CreateFileW(path, GENERIC_READ, SHARE_ALL, None, OPEN_EXISTING, 0, None)
    if handle in (None, ctypes.c_void_p(-1).value):  # WinBase.h INVALID_HANDLE_VALUE
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return io.open(msvcrt.open_osfhandle(handle, os.O_RDONLY), "rb")
    except Exception:
        k32.CloseHandle(handle)
        raise


class Rewritten:
    """Files that the game writes anew under the same name again and again, each read through a handle that stays open.

    Opening a file somebody has just written costs about 8 ms on the laptop, reading it through a handle that is open already 0.1 ms
    (27.12.2026, belege/2026-12-26_raubzug/datei_dauer.txt). When the game has put another file under this name, that one is opened."""

    def __init__(self):
        self.files = {}

    def read(self, path):
        """The bytes of the file as they are now."""
        file, now = self.files.get(path), os.stat(path)
        if file is not None and not os.path.samestat(now, os.fstat(file.fileno())):
            file.close()
            file = None
        if file is None:
            file = self.files[path] = open_shared(path)
        # past the buffer: it would give again what it has read before
        file.raw.seek(0)
        return file.raw.readall()


class Growing:
    """A file the game keeps adding to - its log -, held open for reading.

    Opening a file after something was written to it costs about 9 ms on the laptop, whatever its size; reading on through a
    handle that stays open costs 0.02 ms (26.12.2026, belege/2026-12-26_raubzug/kanal_dauer.txt). When the game has
    begun a new file under this name, that one is opened."""

    def __init__(self):
        self.file = None

    def from_here_on(self, path, from_end=True):
        """The file, to be read from its present end (or byte 0 if `from_end=False`) on."""
        now = os.stat(path)
        if self.file is not None and not os.path.samestat(now, os.fstat(self.file.fileno())):
            self.file.close()
            self.file = None
        if self.file is None:
            self.file = open_shared(path)
        self.file.seek(0, os.SEEK_END if from_end else os.SEEK_SET)
        return self.file

    def read_new(self):
        """Read bytes appended since the last read, recovering cleanly if the file was truncated in place."""
        if self.file is None:
            return b""
        if os.fstat(self.file.fileno()).st_size < self.file.tell():
            self.file.seek(0, os.SEEK_SET)
        return self.file.read()

    def close(self):
        if self.file is not None:
            self.file.close()
            self.file = None


class ReplyWaiter:
    """Low-latency non-busy Windows waiter for bridge IPC replies.

    Combines FindFirstChangeNotificationW on the bridge folder (instant ~10 us wake whenever a
    file is created or renamed, such as eye.wake or first creation of antwort.log) with a
    Windows 10+ high-resolution waitable timer (0.5 ms bounded kernel wait with 0% CPU, avoiding
    Windows' default 15.6 ms sleep granularity when NTFS delays directory notifications for an
    open handle)."""

    def __init__(self, folder):
        self.folder = folder
        self.change = None
        self.timer = None
        self._handles = None
        if sys.platform == "win32" and folder and os.path.isdir(folder):
            k32 = kernel()
            change = k32.FindFirstChangeNotificationW(folder, False, FILE_NOTIFY_REPLY)
            if change not in (None, BAD_HANDLE):
                self.change = change
            timer = k32.CreateWaitableTimerExW(
                None, None, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS
            ) or k32.CreateWaitableTimerExW(None, None, 0, TIMER_ALL_ACCESS)
            if timer:
                self.timer = timer
                items = [h for h in (self.change, self.timer) if h]
                self._handles = (wintypes.HANDLE * len(items))(*items)
            elif self.change:
                k32.FindCloseChangeNotification(self.change)
                self.change = None

    def wait(self, seconds):
        """Wait until a folder change arrives or `seconds` elapses."""
        if not self._handles or not self.timer:
            time.sleep(seconds)
            return
        k32 = kernel()
        due = ctypes.c_int64(-max(1, int(seconds * HUNDRED_NS_PER_SECOND)))
        if not k32.SetWaitableTimer(self.timer, ctypes.byref(due), 0, None, None, False):
            time.sleep(seconds)
            return
        woke = k32.WaitForMultipleObjects(len(self._handles), self._handles, False, WAIT_INFINITE)
        if self.change and woke == 0:
            k32.FindNextChangeNotification(self.change)

    def close(self):
        if sys.platform != "win32":
            return
        k32 = kernel()
        if self.change:
            k32.FindCloseChangeNotification(self.change)
            self.change = None
        if self.timer:
            k32.CloseHandle(self.timer)
            self.timer = None
        self._handles = None
