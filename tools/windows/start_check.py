"""Watch a game from its start to its end and report every error myself (Daniel 21.12.2026: "es würde sehr helfen wenn du
die error meldungen selbst liest un isansiehst danke").

    py -3 tools/windows/start_check.py        run it in the background right after a start; it ends when the game ends

Instance from SHC_INSTANZ (default vanilla). The check never looks on a clock (Daniel 21.12.2026 on the waiting times: "Es muss
sofort klappen", "es soll nicht darauf achten es gbti einen pusher der zeigt ob das spiel läuft oder nicht"). It sleeps until
Windows wakes it for one of these events, prints one line at once, and so is the pusher that shows whether the game runs:
  - the game writes a new file into its folder (UCP's log at every start): the game process is found;
  - a window of the game process is shown - its own window too: the logs are read then (ucp3.log, ucp3-error-log.log):
    new ERR/FATAL lines, "villagestudio aktiv";
  - a window is shown that belongs to the game process, or whose title starts with "Stronghold Crusader.exe" (a Windows
    "system error" box such as a missing DLL), and is not the game's own window;
  - the game process ends: its exit code; an exception code (0xC0000000 and up) means a crash;
  - Windows writes an "Application Error" (event 1000) for this game folder: the crash place. It is printed if it has arrived
    when the game ends; the check does not wait for it, because Windows does not always write one.
Exit 0 = the game ended normally after the bridge was active, 1 = an error, a crash or an end without the bridge.

Limits: it learns that the game process started from the first file the game writes into its folder (UCP's log at every start);
a game that ends cleanly before writing anything is not seen. A game that hangs while loading wakes nothing, so the check keeps
sleeping and reports nothing - nothing happened that it could react to.
Windows does NOT wake it when the game's log merely grows: a change to a file that another program holds open is reported
only once someone touches the file (measured 23.12.2026: two checks slept through two minutes of new log lines and woke
the moment another command read the log). So a line in the log is seen at the next real event - a window of the game, its
end - not when it is written.
"""

import ctypes
import io
import json
import os
import re
import sys
from ctypes import wintypes

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INSTANCES = os.path.join(
    os.environ.get("SELFAWARE_VILLAGE_STUDIO_PATH")
    or os.path.join(os.path.dirname(REPO), "VillageStudio"),
    "lib",
    "instanzen.json",
)
EXE = "Stronghold Crusader.exe"
# the game's own windows (main window, hidden helpers)
GAME_TITLES = ("", "Stronghold Crusader", "Crusader")
LOGS = ("ucp3-error-log.log", "ucp3.log")

INFINITE = 0xFFFFFFFF  # source: WinBase.h INFINITE - sleep until the next event, without a clock
QS_ALLINPUT = 0x04FF  # source: WinUser.h QS_ALLINPUT
EVENT_OBJECT_SHOW = 0x8002  # source: WinUser.h EVENT_OBJECT_SHOW
WINEVENT_OUTOFCONTEXT = 0  # source: WinUser.h WINEVENT_OUTOFCONTEXT
FILE_NOTIFY = 0x01 | 0x08 | 0x10  # source: WinNT.h FILE_NOTIFY_CHANGE_FILE_NAME|SIZE|LAST_WRITE
EVT_FUTURE = 1  # source: winevt.h EvtSubscribeToFutureEvents
EVT_RENDER_XML = 1  # source: winevt.h EvtRenderEventXml
SYNCHRONIZE = 0x00100000  # source: WinNT.h SYNCHRONIZE
QUERY_LIMITED = 0x1000  # source: WinNT.h PROCESS_QUERY_LIMITED_INFORMATION
SYNCHRONIZE_QUERY = SYNCHRONIZE | QUERY_LIMITED
BAD_HANDLE = ctypes.c_void_p(-1).value  # source: WinBase.h INVALID_HANDLE_VALUE
# event XML: <Data Name='AppName'>Stronghold Crusader.exe</Data>
DATA = re.compile(r"<Data(?: Name='([^']*)')?>([^<]*)</Data>")

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
u32 = ctypes.WinDLL("user32", use_last_error=True)
wevt = ctypes.WinDLL("wevtapi", use_last_error=True)
H = wintypes.HANDLE
k32.FindFirstChangeNotificationW.restype = H
k32.FindFirstChangeNotificationW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL, wintypes.DWORD]
k32.FindNextChangeNotification.argtypes = [H]
k32.FindCloseChangeNotification.argtypes = [H]
k32.CreateEventW.restype = H
k32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
k32.OpenProcess.restype = H
k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
k32.GetExitCodeProcess.argtypes = [H, ctypes.POINTER(wintypes.DWORD)]
k32.QueryFullProcessImageNameW.argtypes = [
    H,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
]
k32.CreateToolhelp32Snapshot.restype = H
k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
k32.WaitForSingleObject.argtypes = [H, wintypes.DWORD]
k32.WaitForSingleObject.restype = wintypes.DWORD
k32.CloseHandle.argtypes = [H]
u32.MsgWaitForMultipleObjects.argtypes = [
    wintypes.DWORD,
    ctypes.POINTER(H),
    wintypes.BOOL,
    wintypes.DWORD,
    wintypes.DWORD,
]
u32.MsgWaitForMultipleObjects.restype = wintypes.DWORD
u32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
u32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
u32.GetAncestor.restype = wintypes.HWND
u32.PeekMessageW.argtypes = [
    ctypes.POINTER(wintypes.MSG),
    wintypes.HWND,
    wintypes.UINT,
    wintypes.UINT,
    wintypes.UINT,
]
u32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
u32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
WINEVENTPROC = ctypes.WINFUNCTYPE(
    None,
    H,
    wintypes.DWORD,
    wintypes.HWND,
    wintypes.LONG,
    wintypes.LONG,
    wintypes.DWORD,
    wintypes.DWORD,
)
u32.SetWinEventHook.argtypes = [
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.HMODULE,
    WINEVENTPROC,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.DWORD,
]
u32.SetWinEventHook.restype = H
u32.UnhookWinEvent.argtypes = [H]
wevt.EvtSubscribe.restype = H
wevt.EvtSubscribe.argtypes = [
    H,
    H,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    H,
    ctypes.c_void_p,
    ctypes.c_void_p,
    wintypes.DWORD,
]
wevt.EvtNext.argtypes = [
    H,
    wintypes.DWORD,
    ctypes.POINTER(H),
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
]
wevt.EvtRender.argtypes = [
    H,
    H,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.c_void_p,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.POINTER(wintypes.DWORD),
]
wevt.EvtClose.argtypes = [H]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


k32.Process32FirstW.argtypes = [H, ctypes.POINTER(PROCESSENTRY32W)]
k32.Process32NextW.argtypes = [H, ctypes.POINTER(PROCESSENTRY32W)]


HILLCLIMB_FOLDERS = {
    "hillclimb-vanilla": "Hillclimb-Vanilla",
    "hillclimb-ascension": "Hillclimb-Ascension",
}


def registry_path():
    """Return the active instance registry path (`SHC_INSTANZEN_DATEI` when set, else `INSTANCES`)."""
    override = os.environ.get("SHC_INSTANZEN_DATEI", "").strip()
    return override or INSTANCES


def folder(instance=None):
    if instance is None and os.environ.get(
        "START_CHECK_FOLDER"
    ):  # explicit bound root or stand-in game folder
        return os.path.normcase(os.path.normpath(os.path.abspath(os.environ["START_CHECK_FOLDER"])))
    if instance is None and os.environ.get("SHC_SPIELORDNER"):
        return os.path.normcase(os.path.normpath(os.path.abspath(os.environ["SHC_SPIELORDNER"])))
    want = (
        str(instance).strip()
        if instance is not None
        else os.environ.get("SHC_INSTANZ", "vanilla").strip() or "vanilla"
    )
    # 1. Explicit existing directory path (e.g. provisioned isolated worker root)
    if os.path.isdir(want):
        return os.path.normcase(os.path.normpath(os.path.abspath(want)))
    # 2. Registry lookup (`SHC_INSTANZEN_DATEI` when set, else VillageStudio/lib/instanzen.json)
    registry_file = registry_path()
    if os.path.isfile(registry_file):
        with io.open(registry_file, encoding="utf-8") as f:
            lst = json.load(f)
        want_low = want.lower()
        for e in lst["instanzen"]:
            if want_low == str(e["name"]).lower() or want == str(e["nummer"]):
                if e.get("pfad"):
                    return os.path.normcase(os.path.normpath(os.path.abspath(str(e["pfad"]))))
                entry_dir = str(e["ordner"])
                if os.path.isabs(entry_dir):
                    return os.path.normcase(os.path.normpath(entry_dir))
                return os.path.normcase(
                    os.path.normpath(os.path.abspath(os.path.join(lst["stamm"], entry_dir)))
                )
    # 3. Deterministic Hillclimb workspace aliases (`hillclimb-vanilla`, `hillclimb-ascension`)
    hc_dir = HILLCLIMB_FOLDERS.get(want.lower())
    if hc_dir:
        return os.path.normcase(os.path.normpath(os.path.join(os.path.dirname(REPO), hc_dir)))
    sys.exit("instance %r not in %s" % (want, registry_file))


def game_process(base):
    """(pid, handle) of the running game started from this instance's folder, else (None, None)."""
    snap = k32.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
    if snap in (None, BAD_HANDLE):
        return (None, None)
    found = (None, None)
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower() == EXE.lower():
                h = k32.OpenProcess(SYNCHRONIZE_QUERY, False, e.th32ProcessID)
                if h:
                    buf = ctypes.create_unicode_buffer(1024)
                    n = wintypes.DWORD(1024)
                    if (
                        k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n))
                        and os.path.normcase(os.path.dirname(buf.value)) == base
                    ):
                        found = (e.th32ProcessID, h)
                        break
                    k32.CloseHandle(h)
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return found


def is_error(line):
    """A line of UCP's logs that reports an error. UCP's logger names its levels INFO, WARN, ERR and FATL (read in
    ucp.dll on 23.12.2026; a line never says FATAL as a level, the word is kept for a message that carries it)."""
    return "ERR|" in line or "FATL|" in line or "FATAL" in line


class FILETIME(ctypes.Structure):
    _fields_ = [("low", wintypes.DWORD), ("high", wintypes.DWORD)]


FILETIME_PER_SECOND = 10_000_000  # source: Windows API, a FILETIME counts tenths of a microsecond
FILETIME_AT_1970 = (
    116_444_736_000_000_000  # source: Windows API docs, the FILETIME of 1970-01-01 (the Unix start)
)
EVT_QUERY_NEWEST_FIRST = (
    0x1 | 0x200
)  # source: winevt.h EvtQueryChannelPath | EvtQueryReverseDirection
k32.GetProcessTimes.argtypes = [H] + [ctypes.POINTER(FILETIME)] * 4
wevt.EvtQuery.restype = H
wevt.EvtQuery.argtypes = [H, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
EVENT_TIME = re.compile(r"TimeCreated SystemTime='([^']+)'")


def process_started(pid):
    """When this process was started (seconds since 1970, the clock of time.time); None if it cannot be read."""
    handle = k32.OpenProcess(QUERY_LIMITED, False, pid)
    if not handle:
        return None
    try:
        made, ended, kernel, user = FILETIME(), FILETIME(), FILETIME(), FILETIME()
        ok = k32.GetProcessTimes(
            handle,
            ctypes.byref(made),
            ctypes.byref(ended),
            ctypes.byref(kernel),
            ctypes.byref(user),
        )
    finally:
        k32.CloseHandle(handle)
    if not ok:
        return None
    return (((made.high << 32) | made.low) - FILETIME_AT_1970) / FILETIME_PER_SECOND


def event_xml(event):
    """One Windows event as its XML text."""
    need, props = wintypes.DWORD(), wintypes.DWORD()
    wevt.EvtRender(None, event, EVT_RENDER_XML, 0, None, ctypes.byref(need), ctypes.byref(props))
    buf = ctypes.create_unicode_buffer(need.value // 2 + 1)
    wevt.EvtRender(
        None, event, EVT_RENDER_XML, need.value, buf, ctypes.byref(need), ctypes.byref(props)
    )
    return buf.value


def crash_text(xml, base):
    """What an "Application Error" event says about the game in this folder, or None if it is about something else."""
    data = {name or str(i): value for i, (name, value) in enumerate(DATA.findall(xml))}
    path = os.path.normcase(os.path.dirname(data.get("AppPath", "")))
    if data.get("AppName", "").lower() != EXE.lower() or path != base:
        return None
    return "exception %s at %s+%s" % (
        data.get("ExceptionCode", "?"),
        data.get("ModuleName", "?"),
        data.get("FaultingOffset", "?"),
    )


def event_time(xml):
    """When Windows stored this event (seconds since 1970), or None."""
    import datetime

    stamp = EVENT_TIME.search(xml)
    if not stamp:
        return None
    head, _, fraction = stamp.group(1).rstrip("Z").partition(".")
    return datetime.datetime.fromisoformat(
        head + "." + (fraction + "000000")[:6] + "+00:00"
    ).timestamp()


def crashes_since(base, since):
    """Windows' crash reports (Application Error, event 1000) about the game in this folder that are newer than `since`
    (seconds since 1970), newest first, as (when, text). Read from the event log as it stands - nothing is waited for."""
    found = []
    query = wevt.EvtQuery(None, "Application", "*[System[(EventID=1000)]]", EVT_QUERY_NEWEST_FIRST)
    if not query:
        return found
    arr = (H * 1)()
    got = wintypes.DWORD()
    try:
        # INFINITE: come back when the next stored event is at hand; at the end of the log EvtNext says "no more" at once
        while wevt.EvtNext(query, 1, arr, INFINITE, 0, ctypes.byref(got)):
            try:
                xml = event_xml(arr[0])
            finally:
                wevt.EvtClose(arr[0])
            when = event_time(xml)
            if when is None:
                continue
            if when < since:
                break  # newest first: everything from here on is older
            report = crash_text(xml, base)
            if report:
                found.append((when, report))
    finally:
        wevt.EvtClose(query)
    return found


WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
u32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
u32.IsWindowVisible.argtypes = [wintypes.HWND]
u32.IsHungAppWindow.argtypes = [wintypes.HWND]
k32.OpenMutexW.restype = H
k32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]


def game_windows(pid):
    """What is on screen for this game right now: (own, other). own = the game's own visible windows as (title, hung),
    hung being Windows' own judgement that the window does not react (IsHungAppWindow). other = titles of every other
    visible window of the game process and of Windows' error boxes about the game ("Stronghold Crusader.exe - ...")."""
    own, other = [], []

    @WNDENUMPROC
    def each(hwnd, _):
        if not u32.IsWindowVisible(hwnd):
            return True
        buf = ctypes.create_unicode_buffer(256)
        u32.GetWindowTextW(hwnd, buf, 256)
        title = buf.value
        owner = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and title in GAME_TITLES:
            own.append((title, bool(u32.IsHungAppWindow(hwnd))))
        elif owner.value == pid or title.lower().startswith(EXE.lower()):
            other.append(title)
        return True

    u32.EnumWindows(each, 0)
    return own, other


def lock_held(name):
    """True while some process holds the named lock of Windows (SamurAI's starter holds one per instance)."""
    handle = k32.OpenMutexW(SYNCHRONIZE, False, name)
    if not handle:
        return False
    k32.CloseHandle(handle)
    return True


class Check:
    def __init__(self, base):
        self.base = base
        self.errors, self.active, self.done, self.code = 0, False, False, None
        self.seen = set()
        self.lines = []  # everything said so far, for a caller that wants the reason of a failure
        self.until, self.found = None, False
        self.window = False  # the game's own window has been shown
        self.pid, self.proc = game_process(base)
        # a log that exists before the game runs is the last start's; once the game runs, its log is read from the top
        self.offset = {n: (0 if self.pid else self._size(n)) for n in LOGS}

    def _size(self, name):
        p = os.path.join(self.base, name)
        return os.path.getsize(p) if os.path.exists(p) else 0

    def say(self, line):
        self.lines.append(line)
        print(line, flush=True)

    def read_logs(self):
        for name in LOGS:
            p = os.path.join(self.base, name)
            if not os.path.exists(p):
                continue
            if os.path.getsize(p) < self.offset[name]:  # UCP wrote the file anew: a new start
                self.offset[name] = 0
            with io.open(p, "rb") as f:
                f.seek(self.offset[name])
                raw = f.read()
            end = (
                raw.rfind(b"\n") + 1
            )  # only whole lines; a line still being written is read with the next change
            self.offset[name] += end
            for line in raw[:end].decode("utf-8", "replace").splitlines():
                if is_error(line) and line not in self.seen:
                    self.seen.add(line)
                    self.errors += 1
                    self.say("ERROR in %s: %s" % (name, line.strip()))
                if "villagestudio aktiv" in line and not self.active:
                    self.active = True
                    self.say("OK: villagestudio aktiv")
                if self.until and self.until in line:
                    self.found = True

    def window_shown(self, hwnd):
        if u32.GetAncestor(hwnd, 2) != hwnd:  # GA_ROOT: only top-level windows
            return
        buf = ctypes.create_unicode_buffer(256)
        u32.GetWindowTextW(hwnd, buf, 256)
        title = buf.value
        pid = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if self.pid is None and self.code is None:
            self.pid, self.proc = game_process(self.base)
        ours = self.pid is not None and pid.value == self.pid
        if ours:
            # a window of the game is a sign from the game itself: read its logs now (their growth alone wakes nothing)
            self.read_logs()
            if title in GAME_TITLES:
                self.window = True
        # a Windows error box about the game is titled "<program> - <error>", e.g. "Stronghold Crusader.exe - Systemfehler"
        about_us = title.lower().startswith(EXE.lower())
        if title in GAME_TITLES or not (ours or about_us):
            return
        key = (pid.value, title)
        if key not in self.seen:
            self.seen.add(key)
            self.errors += 1
            self.say("WINDOW: process %d shows '%s'" % (pid.value, title))

    def crash_events(self, sub):
        arr = (H * 1)()
        got = wintypes.DWORD()
        # 0 = EvtNext returns at once when no event is left; it is no waiting time
        while wevt.EvtNext(sub, 1, arr, 0, 0, ctypes.byref(got)):
            try:
                xml = event_xml(arr[0])
            finally:
                wevt.EvtClose(arr[0])
            report = crash_text(xml, self.base)
            if report:
                self.errors += 1
                self.say("CRASH (Windows event 1000): " + report)

    def process_ended(self):
        code = wintypes.DWORD()
        k32.GetExitCodeProcess(self.proc, ctypes.byref(code))
        k32.CloseHandle(self.proc)
        self.proc = None
        self.code = code.value
        if self.code >= 0xC0000000:  # an exception code: the game crashed
            self.say("CRASH: game ended with exception code 0x%08X" % self.code)
            self.errors += 1
        else:
            self.say("GAME ENDED with exit code %d" % self.code)
            if not self.active or self.code != 0:
                self.errors += 1
        self.done = True

    def run(self, until=None, window=False):
        """Watch until the game ends or an error shows. With `until` (a text): also stop as soon as a line of the game's
        logs holds that text. With `window`: also stop once the game's own window has been shown - for a caller that
        goes on from there (shc.start)."""
        self.until, self.found = until, False
        change = signal = sub = hook = None
        try:
            change = k32.FindFirstChangeNotificationW(self.base, False, FILE_NOTIFY)
            if change in (None, BAD_HANDLE):
                change = None
                self.say("cannot watch %s (error %d)" % (self.base, ctypes.get_last_error()))
                return 1
            signal = k32.CreateEventW(None, False, False, None)
            if not signal:
                self.say("cannot create wait event (error %d)" % ctypes.get_last_error())
                return 1
            sub = wevt.EvtSubscribe(
                None,
                signal,
                "Application",
                "*[System[(EventID=1000)]]",
                None,
                None,
                None,
                EVT_FUTURE,
            )

            def on_show(hook_h, ev, hwnd, obj, child, thread, stamp):
                if obj == 0 and child == 0 and hwnd:  # OBJID_WINDOW, the window itself
                    self.window_shown(hwnd)

            callback = WINEVENTPROC(on_show)
            hook = u32.SetWinEventHook(
                EVENT_OBJECT_SHOW, EVENT_OBJECT_SHOW, None, callback, 0, 0, WINEVENT_OUTOFCONTEXT
            )
            if not hook or not sub:
                self.say(
                    "cannot watch windows or crash reports (hook %s, subscription %s)"
                    % (bool(hook), bool(sub))
                )
                self.errors += 1
            self.say(
                "watching %s (game %s)"
                % (self.base, "running, pid %d" % self.pid if self.pid else "not running yet")
            )
            self.read_logs()
            msg = wintypes.MSG()
            while (
                not self.done
                and not self.errors
                and not self.found
                and not (window and self.window)
            ):
                handles = [change, signal] + ([self.proc] if self.proc else [])
                arr = (H * len(handles))(*handles)
                r = u32.MsgWaitForMultipleObjects(len(handles), arr, False, INFINITE, QS_ALLINPUT)
                if r == 0:
                    if not k32.FindNextChangeNotification(change):
                        self.say(
                            "the game folder can no longer be watched (error %d)"
                            % ctypes.get_last_error()
                        )
                        self.errors += 1
                    if self.proc is None and self.code is None:
                        self.pid, self.proc = game_process(self.base)
                        if self.pid:
                            self.say("game process %d started" % self.pid)
                    self.read_logs()
                elif r == 1:
                    self.crash_events(sub)
                elif r == 2 and len(handles) == 3:
                    self.read_logs()
                    self.process_ended()
                    self.crash_events(sub)  # a crash report that has already arrived
                elif r == len(handles):
                    while u32.PeekMessageW(
                        ctypes.byref(msg), None, 0, 0, 1
                    ):  # PM_REMOVE; delivers the window events
                        u32.TranslateMessage(ctypes.byref(msg))
                        u32.DispatchMessageW(ctypes.byref(msg))
                else:
                    self.say("wait failed (%d), error %d" % (r, ctypes.get_last_error()))
                    self.errors += 1
            return 1 if self.errors else 0
        finally:
            if hook:
                u32.UnhookWinEvent(hook)
            if sub:
                wevt.EvtClose(sub)
            if change not in (None, BAD_HANDLE):
                k32.FindCloseChangeNotification(change)
            if signal:
                k32.CloseHandle(signal)
            if self.proc:
                k32.CloseHandle(self.proc)
                self.proc = None  # a later run finds the process again instead of sleeping on a closed handle


if __name__ == "__main__":
    sys.exit(Check(folder()).run())
