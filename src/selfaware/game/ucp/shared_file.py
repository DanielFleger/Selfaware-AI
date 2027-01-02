"""Files that the running game writes, opened for reading without standing in its way."""

import ctypes
import io
import os
import sys
import threading
from ctypes import wintypes

GENERIC_READ = 0x80000000  # source: WinNT.h GENERIC_READ
SHARE_ALL = (
    0x1 | 0x2 | 0x4
)  # source: WinNT.h FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE
OPEN_EXISTING = 3  # source: fileapi.h OPEN_EXISTING
_kernel = []  # kernel32 with CreateFileW declared, made at the first use
_kernel_lock = threading.Lock()


def kernel():
    if not _kernel:
        with _kernel_lock:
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
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY)
    except Exception:
        k32.CloseHandle(handle)
        raise
    try:
        return io.open(fd, "rb")
    except Exception:
        os.close(fd)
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
        if file is not None and (file.closed or not os.path.samestat(now, os.fstat(file.fileno()))):
            self.files.pop(path, None)
            file.close()
            file = None
        if file is None:
            file = self.files[path] = open_shared(path)
        # past the buffer: it would give again what it has read before
        file.raw.seek(0)
        return file.raw.readall()

    def close(self):
        """Close every handle held open."""
        files = list(self.files.values())
        self.files.clear()
        for file in files:
            try:
                file.close()
            except OSError:
                pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class Growing:
    """A file the game keeps adding to - its log -, held open for reading.

    Opening a file after something was written to it costs about 9 ms on the laptop, whatever its size; reading on through a
    handle that stays open costs 0.02 ms (26.12.2026, belege/2026-12-26_raubzug/kanal_dauer.txt). When the game has
    begun a new file under this name, that one is opened."""

    def __init__(self):
        self.file = None

    def from_here_on(self, path):
        """The file, to be read from its present end on: read() then gives what has been added since the last call."""
        now = os.stat(path)
        if self.file is not None and (
            self.file.closed or not os.path.samestat(now, os.fstat(self.file.fileno()))
        ):
            file, self.file = self.file, None
            file.close()
        if self.file is None:
            self.file = open_shared(path)
        self.file.seek(0, os.SEEK_END)
        return self.file

    def close(self):
        """Close the open log handle, if any."""
        file, self.file = self.file, None
        if file is not None:
            try:
                file.close()
            except OSError:
                pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
